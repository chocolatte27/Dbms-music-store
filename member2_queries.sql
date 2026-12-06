USE Chinook;

-- 1. Tracks with artist, album and genre
SELECT t.TrackId, t.Name AS Track, ar.Name AS Artist,
       al.Title AS Album, g.Name AS Genre, t.UnitPrice AS Price
FROM Track t
LEFT JOIN Album al ON t.AlbumId = al.AlbumId
LEFT JOIN Artist ar ON al.ArtistId = ar.ArtistId
LEFT JOIN Genre g ON t.GenreId = g.GenreId;

-- 2. Longest tracks
SELECT Name, Milliseconds
FROM Track
ORDER BY Milliseconds DESC
LIMIT 10;

-- 3. Tracks in a price range
SELECT Name, UnitPrice
FROM Track
WHERE UnitPrice BETWEEN 0.99 AND 1.99;

-- 4. Most popular genres by quantity purchased
SELECT g.Name AS Genre, SUM(il.Quantity) AS TotalPurchased
FROM InvoiceLine il
JOIN Track t ON il.TrackId = t.TrackId
JOIN Genre g ON t.GenreId = g.GenreId
GROUP BY g.GenreId, g.Name
ORDER BY TotalPurchased DESC;

-- View
CREATE OR REPLACE VIEW Track_Catalog_View AS
SELECT t.TrackId, t.Name AS TrackName, ar.Name AS ArtistName,
       al.Title AS AlbumTitle, g.Name AS Genre, mt.Name AS MediaType,
       t.Milliseconds, t.UnitPrice
FROM Track t
LEFT JOIN Album al ON t.AlbumId = al.AlbumId
LEFT JOIN Artist ar ON al.ArtistId = ar.ArtistId
LEFT JOIN Genre g ON t.GenreId = g.GenreId
JOIN MediaType mt ON t.MediaTypeId = mt.MediaTypeId;

SELECT * FROM Track_Catalog_View LIMIT 20;