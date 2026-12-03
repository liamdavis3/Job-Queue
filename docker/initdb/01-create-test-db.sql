-- Separate database for the test suite, so tests can truncate freely
-- without touching real job data. Runs only on first start of a new volume.
CREATE DATABASE jobq_test OWNER jobq;
