-- Runs once when the local Postgres volume is created.
-- `docmate` owns the schema and runs migrations. `docmate_app` is what the API uses:
-- it is not the owner and not a superuser, so row-level security always applies to it.
CREATE ROLE docmate_app LOGIN PASSWORD 'docmate_app';
GRANT CONNECT ON DATABASE docmate TO docmate_app;
GRANT USAGE ON SCHEMA public TO docmate_app;
ALTER DEFAULT PRIVILEGES FOR ROLE docmate IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO docmate_app;
ALTER DEFAULT PRIVILEGES FOR ROLE docmate IN SCHEMA public
    GRANT USAGE, SELECT ON SEQUENCES TO docmate_app;
