-- =====================================================================
-- Member 4 : Invoice & Sales Management   (tables: Invoice, InvoiceLine)
-- ONE FILE. Run top to bottom; it finishes without errors.
-- Safe to re-run (setup parts are idempotent).
-- Run AFTER importing Chinook (see note in PART 1).
-- =====================================================================
USE Chinook;

-- =====================================================================
-- PART 1 : SETUP  (one-time; re-running is harmless)
-- =====================================================================

-- 1a. Auto-increment fix.
--     Needed ONLY if you imported the plain Chinook_MySql.sql.
--     If you imported Chinook_MySql_AutoIncrementPKs.sql, these are no-ops.
SET FOREIGN_KEY_CHECKS = 0;
ALTER TABLE Invoice     MODIFY InvoiceId     INT NOT NULL AUTO_INCREMENT;
ALTER TABLE InvoiceLine MODIFY InvoiceLineId INT NOT NULL AUTO_INCREMENT;
SET FOREIGN_KEY_CHECKS = 1;

-- 1b. Audit table (original Chinook tables are not otherwise modified)
CREATE TABLE IF NOT EXISTS Invoice_Audit (
    AuditId     INT AUTO_INCREMENT PRIMARY KEY,
    InvoiceId   INT            NOT NULL,
    CustomerId  INT            NOT NULL,
    Total       DECIMAL(10,2)  NOT NULL,
    ActionType  VARCHAR(20)    NOT NULL,
    ActionTime  TIMESTAMP      DEFAULT CURRENT_TIMESTAMP
);

-- 1c. Trigger: log every newly inserted invoice
DROP TRIGGER IF EXISTS trg_invoice_after_insert;

DELIMITER $$
CREATE TRIGGER trg_invoice_after_insert
AFTER INSERT ON Invoice
FOR EACH ROW
BEGIN
    INSERT INTO Invoice_Audit (InvoiceId, CustomerId, Total, ActionType)
    VALUES (NEW.InvoiceId, NEW.CustomerId, NEW.Total, 'INSERT');
END$$
DELIMITER ;

-- 1d. Transaction as a stored procedure:
--     creates an invoice + its line; COMMITs on success,
--     ROLLBACKs automatically if anything fails.
DROP PROCEDURE IF EXISTS sp_create_invoice;

DELIMITER $$
CREATE PROCEDURE sp_create_invoice(
    IN p_customer_id INT,
    IN p_track_id    INT,
    IN p_quantity    INT
)
BEGIN
    DECLARE v_price DECIMAL(10,2);
    DECLARE v_invoice_id INT;

    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        SELECT 'ROLLED BACK - nothing was saved' AS Result;
    END;

    START TRANSACTION;

    SELECT UnitPrice INTO v_price FROM Track WHERE TrackId = p_track_id;

    INSERT INTO Invoice (CustomerId, InvoiceDate, BillingAddress, BillingCity,
                         BillingState, BillingCountry, BillingPostalCode, Total)
    SELECT CustomerId, NOW(), Address, City, State, Country, PostalCode,
           IFNULL(v_price, 0) * p_quantity
    FROM Customer WHERE CustomerId = p_customer_id;

    IF ROW_COUNT() = 0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Customer not found';
    END IF;

    SET v_invoice_id = LAST_INSERT_ID();

    -- Fails with a foreign-key error if the TrackId does not exist
    INSERT INTO InvoiceLine (InvoiceId, TrackId, UnitPrice, Quantity)
    VALUES (v_invoice_id, p_track_id, IFNULL(v_price, 0), p_quantity);

    COMMIT;
    SELECT 'COMMITTED' AS Result, v_invoice_id AS InvoiceId;
END$$
DELIMITER ;

-- =====================================================================
-- PART 2 : QUERIES  
-- =====================================================================

-- Q1. Invoices with customer names
SELECT i.InvoiceId,
       i.InvoiceDate,
       CONCAT(c.FirstName, ' ', c.LastName) AS CustomerName,
       i.BillingCountry,
       i.Total
FROM Invoice i
JOIN Customer c ON c.CustomerId = i.CustomerId
ORDER BY i.InvoiceDate DESC;

-- Q2. Total revenue
SELECT ROUND(SUM(Total), 2) AS TotalRevenue,
       COUNT(*)             AS InvoiceCount
FROM Invoice;

-- Q3. Customers with the highest spending (top 10)
SELECT c.CustomerId,
       CONCAT(c.FirstName, ' ', c.LastName) AS CustomerName,
       c.Country,
       ROUND(SUM(i.Total), 2) AS TotalSpent
FROM Customer c
JOIN Invoice i ON i.CustomerId = c.CustomerId
GROUP BY c.CustomerId, c.FirstName, c.LastName, c.Country
ORDER BY TotalSpent DESC
LIMIT 10;

-- Q4. Most purchased tracks (top 10)
SELECT t.TrackId,
       t.Name AS TrackName,
       SUM(il.Quantity) AS TimesPurchased
FROM InvoiceLine il
JOIN Track t ON t.TrackId = il.TrackId
GROUP BY t.TrackId, t.Name
ORDER BY TimesPurchased DESC, t.Name
LIMIT 10;

-- Q5. Revenue by country (sales report)
SELECT BillingCountry,
       COUNT(*)             AS Invoices,
       ROUND(SUM(Total), 2) AS Revenue
FROM Invoice
GROUP BY BillingCountry
ORDER BY Revenue DESC;

-- Q6. Revenue by year (sales report)
SELECT YEAR(InvoiceDate)    AS SalesYear,
       COUNT(*)             AS Invoices,
       ROUND(SUM(Total), 2) AS Revenue
FROM Invoice
GROUP BY YEAR(InvoiceDate)
ORDER BY SalesYear;

-- =====================================================================
-- PART 3 : TRANSACTION + TRIGGER DEMO  (run once for screenshots;
--          each run adds one test invoice)
-- =====================================================================

-- Demo 1: success -> COMMIT (customer 1 buys 2 x track 1)
CALL sp_create_invoice(1, 1, 2);

-- Demo 2: failure -> ROLLBACK (track 999999 does not exist)
CALL sp_create_invoice(2, 999999, 1);

-- Proof: the failed invoice does not exist, the audit log has only the good one
SELECT * FROM Invoice_Audit ORDER BY AuditId DESC LIMIT 5;
SELECT * FROM Invoice       ORDER BY InvoiceId DESC LIMIT 3;
SELECT * FROM InvoiceLine   ORDER BY InvoiceLineId DESC LIMIT 3;