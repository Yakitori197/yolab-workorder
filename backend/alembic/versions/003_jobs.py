"""Tenant jobs, leased to workers without granting a global table scan."""

from alembic import op

revision = "003"
down_revision = "002"


def upgrade():
    op.execute("""
    create table jobs(
      tenant_id uuid not null, id uuid default gen_random_uuid(), user_id uuid not null,
      kind text not null, dedupe text not null, input jsonb not null, upload bytea,
      state text not null default 'queued' check(state in ('queued','running','ready','failed','confirmed')),
      attempts int not null default 0, available timestamptz not null default now(),
      expires timestamptz not null default now()+interval '24 hours', result jsonb,
      primary key(tenant_id,id), unique(tenant_id,user_id,kind,dedupe),
      foreign key(tenant_id,user_id) references users);
    create index claimable on jobs(available) where state in ('queued','running');
    create index expiring on jobs(expires);
    create index orders_created on work_orders(tenant_id,created_at desc,id);
    create index orders_due on work_orders(tenant_id,due_at);
    create index inspection_time on inspections(tenant_id,inspected_at);
    create index inspection_order on inspections(tenant_id,order_id,round);
    alter table jobs enable row level security;
    alter table jobs force row level security;
    create policy provisioning on jobs to wo_owner using(true) with check(true);
    create policy scoped on jobs to wo_app using(tenant_id=nullif(current_setting('wo.tenant',true),'')::uuid)
      with check(tenant_id=nullif(current_setting('wo.tenant',true),'')::uuid);
    grant select,insert,update on jobs to wo_app;
    create function claim_job() returns table(company uuid,job uuid,lease int)
    language plpgsql security definer set search_path=pg_catalog,public as $$
    begin
      delete from public.jobs where expires<=now();
      update public.jobs set state='failed',upload=null where state='running' and available<=now() and attempts>=3;
      return query with candidate as (
        select tenant_id,id from public.jobs where state in ('queued','running') and available<=now()
        and attempts<3 order by available,id limit 1 for update skip locked
      ) update public.jobs j set attempts=attempts+1,state='running',available=clock_timestamp()+interval '2 minutes'
      from candidate c where (j.tenant_id,j.id)=(c.tenant_id,c.id)
      returning j.tenant_id,j.id,j.attempts;
    end $$;
    revoke all on function claim_job() from public;
    grant execute on function claim_job() to wo_app;
    """)


def downgrade():
    op.execute("""
    drop function claim_job();
    drop table jobs;
    drop index orders_created,orders_due,inspection_time,inspection_order;
    """)
