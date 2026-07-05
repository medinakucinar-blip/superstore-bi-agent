# Golden Query Test Suite

Ten question/SQL pairs used to check that the agent joins the correct
tables and picks the correct aggregation for common business questions.
Each was run manually against the loaded warehouse to confirm the
expected SQL returns a sensible, non-empty result before being accepted
as a benchmark.

---

**1. What were total sales and total profit last year?**
```sql
select sum(sales) as total_sales, sum(profit) as total_profit
from fact_sales f
join dim_date d on f.order_date_id = d.date_id
where d.year = (select max(year) from dim_date);
```

**2. Which product category generates the most profit?**
```sql
select p.category, sum(f.profit) as total_profit
from fact_sales f
join dim_product p on f.product_id = p.product_id
group by p.category
order by total_profit desc;
```

**3. Which region has the lowest average discount?**
```sql
select l.region, avg(f.discount) as avg_discount
from fact_sales f
join dim_location l on f.location_id = l.location_id
group by l.region
order by avg_discount asc;
```

**4. Who are the top 5 customers by total sales?**
```sql
select c.customer_name, sum(f.sales) as total_sales
from fact_sales f
join dim_customer c on f.customer_id = c.customer_id
group by c.customer_name
order by total_sales desc
limit 5;
```

**5. How many orders resulted in a loss (negative profit)?**
```sql
select count(distinct order_id) as loss_making_orders
from fact_sales
where profit < 0;
```

**6. What is the monthly sales trend for the current year?**
```sql
select d.month, d.month_name, sum(f.sales) as monthly_sales
from fact_sales f
join dim_date d on f.order_date_id = d.date_id
where d.year = (select max(year) from dim_date)
group by d.month, d.month_name
order by d.month;
```

**7. Which sub-category has the highest average discount and negative average profit?**
```sql
select p.sub_category, avg(f.discount) as avg_discount, avg(f.profit) as avg_profit
from fact_sales f
join dim_product p on f.product_id = p.product_id
group by p.sub_category
having avg(f.profit) < 0
order by avg_discount desc;
```

**8. What is the customer segment breakdown of total sales?**
```sql
select c.segment, sum(f.sales) as total_sales,
       round(100.0 * sum(f.sales) / sum(sum(f.sales)) over (), 1) as pct_of_total
from fact_sales f
join dim_customer c on f.customer_id = c.customer_id
group by c.segment
order by total_sales desc;
```

**9. Which ship mode is used most often, and what is its average delivery time?**
```sql
select f.ship_mode,
       count(*) as order_lines,
       avg(f.ship_date_id - f.order_date_id) as avg_days_to_ship
from fact_sales f
group by f.ship_mode
order by order_lines desc;
```

**10. What are the top 3 states by profit margin (profit / sales)?**
```sql
select l.state,
       sum(f.profit) / nullif(sum(f.sales), 0) as profit_margin
from fact_sales f
join dim_location l on f.location_id = l.location_id
group by l.state
having sum(f.sales) > 0
order by profit_margin desc
limit 3;
```

---

### Evaluation method

Each query was posed to the agent in natural language. A run counted as a
pass when: (a) the agent queried the correct fact/dimension combination,
(b) the returned figures matched the reference SQL above within rounding,
and (c) the agent stated any assumption it made about ambiguous wording
(for example, query 10 required the agent to decide that "profit margin"
means profit divided by sales, not profit per order).
