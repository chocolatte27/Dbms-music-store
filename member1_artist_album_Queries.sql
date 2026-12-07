use chinook;
use chinook;
select * from artist;
Select * from album;
USE chinook;

SELECT 
    Artist.Name AS Artist_Name,
    COUNT(Album.AlbumId) AS Total_Albums
FROM Artist
LEFT JOIN Album
ON Artist.ArtistId = Album.ArtistId
GROUP BY Artist.ArtistId, Artist.Name
ORDER BY Total_Albums DESC;
USE chinook;

SELECT
    Artist.Name AS Artist_Name,
    Album.Title AS Album_Name
FROM Artist
JOIN Album
ON Artist.ArtistId = Album.ArtistId;
USE chinook;

CREATE OR REPLACE VIEW Artist_Album_View AS
SELECT
    Artist.ArtistId,
    Artist.Name AS Artist_Name,
    Album.AlbumId,
    Album.Title AS Album_Name
FROM Artist
LEFT JOIN Album
ON Artist.ArtistId = Album.ArtistId;
SELECT * FROM Artist_Album_View;
SELECT
    Artist.Name AS Artist_Name,
    Album.Title AS Album_Name
FROM Artist
JOIN Album
ON Artist.ArtistId = Album.ArtistId
WHERE Artist.Name LIKE '%Metal%';
SELECT *
FROM Artist
WHERE Name LIKE '%Queen%';
SELECT MAX(ArtistId) FROM Artist;
INSERT INTO Artist (ArtistId, Name)
VALUES (276, 'Test Artist');SELECT *
FROM Artist
WHERE Name = 'Test Artist';
UPDATE Artist
SET Name = 'Updated Test Artist'
WHERE ArtistId = 276;
SELECT *
FROM Artist
WHERE ArtistId = 276;
DELETE FROM Artist
WHERE Artistid = 276;
USE chinook;

SHOW CREATE TABLE Artist;
SHOW CREATE TABLE Album;
