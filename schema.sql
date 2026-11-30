USE sys;

CREATE DATABASE IF NOT EXISTS ghpp;

USE ghpp;

DROP TABLE IF EXISTS profiles;

CREATE TABLE profiles
(
    username    varchar(39)     not null, -- max characters in a github username is 39
    created_at  datetime        not null, -- utc
    summary     text            not null,
    languages   json            not null,
    PRIMARY KEY (username)
);

DROP USER IF EXISTS 'ghpp-read-write';

CREATE USER 'ghpp-read-write' IDENTIFIED BY 'abc123!!';

GRANT SELECT, INSERT, UPDATE, DELETE ON ghpp.*
    TO 'ghpp-read-write';

FLUSH PRIVILEGES;