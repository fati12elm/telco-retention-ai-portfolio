-- Connect as schema/migration owner, after alembic upgrade head.
-- Create telco_runtime in Neon first, with a separate password.
GRANT CONNECT ON DATABASE :"DBNAME" TO telco_runtime;
GRANT USAGE ON SCHEMA public TO telco_runtime;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE
  public.email_challenges, public.user_sessions, public.account_rate_limits,
  public.oidc_flows, public.oidc_identities TO telco_runtime;
GRANT SELECT, INSERT, UPDATE ON TABLE public.users TO telco_runtime;
GRANT SELECT, INSERT ON TABLE public.account_audit TO telco_runtime;
GRANT SELECT, UPDATE ON TABLE public.account_write_guard TO telco_runtime;
GRANT USAGE ON SEQUENCE public.account_audit_id_seq TO telco_runtime;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
