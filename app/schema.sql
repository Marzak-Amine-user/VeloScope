PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS batches(
    digest TEXT PRIMARY KEY, fetched TEXT NOT NULL, payload BLOB NOT NULL, errors TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS observations(
    code TEXT NOT NULL, reported TEXT NOT NULL, bikes INTEGER CHECK(bikes>=0),
    docks INTEGER CHECK(docks>=0), electric INTEGER CHECK(electric>=0),
    batch TEXT REFERENCES batches(digest), PRIMARY KEY(code,reported)
) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS batches_by_time ON batches(fetched);
CREATE VIEW IF NOT EXISTS hourly AS
SELECT code, substr(reported,1,13) AS hour_utc, count(*) AS samples,
       round(avg(bikes),2) AS mean_bikes, sum(bikes=0) AS empty_samples
FROM observations GROUP BY code,hour_utc;
