"""Identity, session isolation and private login routing."""

from alembic import op

revision = "001"
down_revision = None


def upgrade():
    op.execute("""
    REVOKE CREATE ON SCHEMA public FROM PUBLIC;
    CREATE TABLE tenants (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(), slug text UNIQUE NOT NULL,
      name text NOT NULL, timezone text NOT NULL DEFAULT 'Asia/Taipei');
    CREATE TABLE users (
      tenant_id uuid NOT NULL REFERENCES tenants, id uuid DEFAULT gen_random_uuid(),
      login text NOT NULL, role text NOT NULL CHECK(role IN ('admin','supervisor','operator','inspector')),
      active boolean NOT NULL DEFAULT true, password_hash text NOT NULL,
      must_change_password boolean NOT NULL, temporary_expires_at timestamptz,
      temporary_used_at timestamptz, PRIMARY KEY(tenant_id,id), UNIQUE(tenant_id,login));
    CREATE TABLE sessions (
      tenant_id uuid NOT NULL, id uuid DEFAULT gen_random_uuid(), user_id uuid NOT NULL,
      digest text UNIQUE NOT NULL, restricted boolean NOT NULL, expires_at timestamptz NOT NULL,
      last_seen timestamptz DEFAULT now() NOT NULL, revoked_at timestamptz,
      PRIMARY KEY(tenant_id,id), FOREIGN KEY(tenant_id,user_id) REFERENCES users(tenant_id,id));
    CREATE TABLE login_limits (bucket text PRIMARY KEY, attempts integer NOT NULL, started timestamptz NOT NULL);
    CREATE TABLE demo_marker(singleton boolean PRIMARY KEY CHECK(singleton));
    CREATE FUNCTION resolve_company(code text) RETURNS uuid LANGUAGE sql SECURITY DEFINER
      SET search_path = pg_catalog, public AS $$ SELECT id FROM public.tenants WHERE slug=code $$;
    CREATE FUNCTION resolve_session(token_hash text) RETURNS uuid LANGUAGE sql SECURITY DEFINER
      SET search_path = pg_catalog, public AS $$ SELECT tenant_id FROM public.sessions WHERE digest=token_hash $$;
    REVOKE ALL ON FUNCTION resolve_company(text),resolve_session(text) FROM PUBLIC;
    GRANT EXECUTE ON FUNCTION resolve_company(text),resolve_session(text) TO wo_app;
    GRANT SELECT ON alembic_version,tenants TO wo_app;
    GRANT SELECT,INSERT,UPDATE ON users,sessions,login_limits TO wo_app;
    """)
    for table, key in (
        ("tenants", "id"),
        ("users", "tenant_id"),
        ("sessions", "tenant_id"),
    ):
        op.execute(f"""
        ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;
        ALTER TABLE {table} FORCE ROW LEVEL SECURITY;
        CREATE POLICY provisioning ON {table} TO wo_owner USING(true) WITH CHECK(true);
        CREATE POLICY scoped ON {table} TO wo_app
          USING ({key}=nullif(current_setting('wo.tenant',true),'')::uuid)
          WITH CHECK ({key}=nullif(current_setting('wo.tenant',true),'')::uuid);
        """)


def downgrade():
    op.execute("""
    DROP FUNCTION resolve_company(text),resolve_session(text);
    DROP TABLE sessions,users,tenants,login_limits,demo_marker;
    """)
