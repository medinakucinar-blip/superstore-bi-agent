-- ============================================================
-- Superstore Sales — Star Schema for Supabase (PostgreSQL)
-- IT 501 Business Intelligence — Final Project
-- ============================================================
-- Design notes:
-- The source file (Superstore Sales, Kaggle) is a single flat
-- table. It is normalized here into one fact table and four
-- dimension tables, connected through surrogate/natural keys.
-- This keeps write-heavy dimension attributes (customer,
-- product, location, date) out of the fact table and gives
-- Superset clean join paths for metric definitions.
-- ============================================================

drop table if exists fact_sales cascade;
drop table if exists dim_customer cascade;
drop table if exists dim_product cascade;
drop table if exists dim_location cascade;
drop table if exists dim_date cascade;

-- ------------------------------------------------------------
-- Dimension: Date
-- ------------------------------------------------------------
create table dim_date (
    date_id         date primary key,
    day             smallint      not null,
    month           smallint      not null,
    month_name      varchar(9)    not null,
    quarter         smallint      not null,
    year            smallint      not null,
    day_of_week     varchar(9)    not null,
    is_weekend      boolean       not null
);

-- ------------------------------------------------------------
-- Dimension: Customer
-- ------------------------------------------------------------
create table dim_customer (
    customer_id     varchar(20)   primary key,
    customer_name   varchar(120)  not null,
    segment         varchar(30)   not null
);

-- ------------------------------------------------------------
-- Dimension: Product
-- ------------------------------------------------------------
create table dim_product (
    product_id      varchar(30)   primary key,
    product_name    varchar(250)  not null,
    category        varchar(50)   not null,
    sub_category    varchar(50)   not null
);

-- ------------------------------------------------------------
-- Dimension: Location
-- ------------------------------------------------------------
create table dim_location (
    location_id     serial        primary key,
    country         varchar(60)   not null,
    city            varchar(80)   not null,
    state           varchar(80)   not null,
    postal_code     varchar(10),
    region          varchar(20)   not null,
    unique (city, state, postal_code, region)
);

-- ------------------------------------------------------------
-- Fact: Sales (grain = one order line item)
-- ------------------------------------------------------------
create table fact_sales (
    sale_id         bigserial     primary key,
    row_id          integer       not null,
    order_id        varchar(20)   not null,
    order_date_id   date          not null references dim_date(date_id),
    ship_date_id    date          not null references dim_date(date_id),
    ship_mode       varchar(30)   not null,
    customer_id     varchar(20)   not null references dim_customer(customer_id),
    product_id      varchar(30)   not null references dim_product(product_id),
    location_id     integer       not null references dim_location(location_id),
    sales           numeric(12,4) not null,
    quantity        integer       not null,
    discount        numeric(5,2)  not null,
    profit          numeric(12,4) not null
);

-- ------------------------------------------------------------
-- Indexes to support the agent's typical filter/aggregate paths
-- ------------------------------------------------------------
create index idx_fact_sales_order_date on fact_sales(order_date_id);
create index idx_fact_sales_customer   on fact_sales(customer_id);
create index idx_fact_sales_product    on fact_sales(product_id);
create index idx_fact_sales_location   on fact_sales(location_id);
create index idx_fact_sales_order_id   on fact_sales(order_id);

-- ------------------------------------------------------------
-- Row Level Security: read-only role for the AI agent
-- ------------------------------------------------------------
alter table fact_sales   enable row level security;
alter table dim_customer enable row level security;
alter table dim_product  enable row level security;
alter table dim_location enable row level security;
alter table dim_date     enable row level security;

create policy read_only_fact_sales   on fact_sales   for select using (true);
create policy read_only_dim_customer on dim_customer for select using (true);
create policy read_only_dim_product  on dim_product  for select using (true);
create policy read_only_dim_location on dim_location for select using (true);
create policy read_only_dim_date     on dim_date     for select using (true);

-- No insert/update/delete policies are defined for the agent
-- role, so the PostgREST/service layer used by the MCP server
-- cannot write to these tables even if a prompt tries to force it.
