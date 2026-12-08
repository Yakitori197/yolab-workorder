"""Manufacturing records and append-only audit."""

from alembic import op

revision = "002"
down_revision = "001"

masters = ("products", "stations", "customers")
tables = (
    *masters,
    "work_orders",
    "order_events",
    "api_keys",
    "inspections",
    "audit_log",
)


def upgrade():
    for table in masters:
        op.execute(f"""create table {table}(
          tenant_id uuid not null references tenants,id uuid default gen_random_uuid(),
          code text not null,name text not null,active boolean not null default true,
          primary key(tenant_id,id),unique(tenant_id,code))""")
    op.execute("""
    create table work_orders(
      tenant_id uuid not null references tenants,id uuid default gen_random_uuid(),
      order_no text not null,product_id uuid not null,station_id uuid not null,customer_id uuid not null,
      assignee_id uuid,quantity int not null check(quantity>0),due_at timestamptz not null,
      status text not null default 'pending' check(status in ('pending','running','waiting','returned','completed','cancelled')),
      round int not null default 1,version int not null default 1,
      submitted_at timestamptz, completed_at timestamptz,created_at timestamptz not null default clock_timestamp(),
      primary key(tenant_id,id),unique(tenant_id,order_no),
      foreign key(tenant_id,product_id) references products,
      foreign key(tenant_id,station_id) references stations,
      foreign key(tenant_id,customer_id) references customers,
      foreign key(tenant_id,assignee_id) references users);
    create table order_events(
      tenant_id uuid not null,id uuid default gen_random_uuid(),order_id uuid not null,seq int not null,
      action text not null,old_status text,status text not null,old_assignee uuid,assignee_id uuid,
      round int not null,actor_id uuid not null,reason text,at timestamptz not null default clock_timestamp(),
      primary key(tenant_id,id),unique(tenant_id,order_id,seq),
      foreign key(tenant_id,order_id) references work_orders,
      foreign key(tenant_id,old_assignee) references users,foreign key(tenant_id,assignee_id) references users,
      foreign key(tenant_id,actor_id) references users);
    create table api_keys(
      tenant_id uuid not null,id uuid default gen_random_uuid(),prefix text unique not null,digest text not null,
      slot text not null check(slot in ('current','previous')),created_by uuid not null,
      created_at timestamptz not null default clock_timestamp(),valid_until timestamptz,revoked_at timestamptz,
      primary key(tenant_id,id),foreign key(tenant_id,created_by) references users);
    create unique index key_slot on api_keys(tenant_id,slot) where revoked_at is null;
    create function resolve_aoi(p text) returns uuid language sql security definer
      set search_path=pg_catalog,public as $$select tenant_id from public.api_keys where prefix=p$$;
    revoke all on function resolve_aoi(text) from public;
    grant execute on function resolve_aoi(text) to wo_app;
    create table inspections(
      tenant_id uuid not null,id uuid default gen_random_uuid(),order_id uuid not null,round int not null,
      source text not null,user_id uuid,key_id uuid,event_id text not null,fingerprint text not null,
      result text not null check(result in ('OK','NG')), defect_code text,
      inspected_at timestamptz not null,received_at timestamptz not null default clock_timestamp(),
      primary key(tenant_id,id),unique(tenant_id,source,event_id),
      check((source='manual' and user_id is not null and key_id is null) or
            (source='aoi' and user_id is null and key_id is not null)),
      check((result='NG')=(defect_code is not null)),
      foreign key(tenant_id,order_id) references work_orders,
      foreign key(tenant_id,user_id) references users,foreign key(tenant_id,key_id) references api_keys);
    create index inspection_round on inspections(tenant_id,order_id,round);
    create table audit_log(
      tenant_id uuid not null references tenants,id uuid default gen_random_uuid(),
      actor text not null,request_id uuid not null,action text not null,entity text not null,target uuid not null,
      before_data jsonb,after_data jsonb,at timestamptz not null default clock_timestamp(),primary key(tenant_id,id));
    create index audit_time on audit_log(tenant_id,at desc);
    create function audit_change() returns trigger language plpgsql security definer
      set search_path=pg_catalog,public as $$
      declare
        omit text[]:=array['digest','password_hash','fingerprint','login','temporary_used_at','temporary_expires_at','reason'];
        who text:=nullif(current_setting('wo.actor',true),'');
      begin
        if tg_table_name='users' and tg_op='UPDATE' and (to_jsonb(old)->>'temporary_used_at') is distinct from (to_jsonb(new)->>'temporary_used_at')
           and (to_jsonb(old)->>'password_hash')=(to_jsonb(new)->>'password_hash') then return new; end if;
        insert into public.audit_log(tenant_id,actor,request_id,action,entity,target,before_data,after_data)
        values(new.tenant_id,coalesce(who,'provisioning'),
          coalesce(nullif(current_setting('wo.request',true),'')::uuid,gen_random_uuid()),
          case when tg_table_name='users' and tg_op='UPDATE' and (to_jsonb(old)->>'password_hash')<>(to_jsonb(new)->>'password_hash') then 'credential_change'
               when tg_table_name='order_events' then to_jsonb(new)->>'action' else lower(tg_op) end,
          tg_table_name,new.id,to_jsonb(old)-omit,to_jsonb(new)-omit);
        return new;
      end $$;
    revoke all on function audit_change() from public;
    grant select on audit_log to wo_app;
    grant select,insert on inspections,order_events to wo_app;
    grant select,insert,update on products,stations,customers,work_orders,api_keys to wo_app;
    """)
    for table in tables:
        op.execute(f"""alter table {table} enable row level security;
        alter table {table} force row level security;
        create policy provisioning on {table} to wo_owner using(true) with check(true);
        create policy scoped on {table} to wo_app
          using(tenant_id=nullif(current_setting('wo.tenant',true),'')::uuid)
          with check(tenant_id=nullif(current_setting('wo.tenant',true),'')::uuid)""")
    for table in (*tables[:-1], "users"):
        op.execute(f"""create trigger record_change after insert or update on {table}
        for each row execute function audit_change()""")


def downgrade():
    op.execute("""drop trigger record_change on users;
    drop function resolve_aoi(text);
    drop table audit_log, inspections, api_keys, order_events, work_orders, products, stations, customers;
    drop function audit_change()""")
