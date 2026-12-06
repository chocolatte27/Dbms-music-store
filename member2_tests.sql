USE Chinook;

-- TEST 1: INSERT (same pattern as the Flask route)
INSERT INTO Track
  (TrackId, Name, AlbumId, MediaTypeId, GenreId, Composer, Milliseconds, Bytes, UnitPrice)
SELECT COALESCE(MAX(TrackId), 0) + 1,
       'Test Track', 1, 1, 1, 'Test Composer', 240000, 5000000, 0.99
FROM Track;

SELECT * FROM Track_Catalog_View WHERE TrackName = 'Test Track';

-- TEST 2: UPDATE
UPDATE Track SET UnitPrice = 1.29 WHERE Name = 'Test Track';
SELECT TrackName, UnitPrice FROM Track_Catalog_View WHERE TrackName = 'Test Track';

-- TEST 3: FOREIGN KEY, should FAIL (GenreId 9999 doesn't exist)
INSERT INTO Track
  (TrackId, Name, AlbumId, MediaTypeId, GenreId, Composer, Milliseconds, Bytes, UnitPrice)
SELECT COALESCE(MAX(TrackId), 0) + 1,
       'Bad Track', 1, 1, 9999, NULL, 1000, 1000, 0.99
FROM Track;

-- TEST 4: FOREIGN KEY on delete, should FAIL (Genre 1 is used by tracks)
DELETE FROM Genre WHERE GenreId = 1;

-- TEST 5: DELETE the test track
DELETE FROM Track WHERE Name = 'Test Track';
SELECT COUNT(*) AS Remaining FROM Track WHERE Name = 'Test Track';  -- expect 0

-- TEST 6: View and JOIN check
SELECT COUNT(*) FROM Track;
SELECT COUNT(*) FROM Track_Catalog_View;   -- should match the line above