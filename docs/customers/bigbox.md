# Big Box: customer notes

How Big Box's data arrives, what profiling found, and how staging cleans it into the
[canonical model](../../schema/README.md).

- **Source:** [M5 Forecasting](https://www.kaggle.com/competitions/m5-forecasting-accuracy),
  Walmart sales data from a 2020 Kaggle competition. Licensed for non-commercial, academic use
  only: raw files never enter the repository, and only derived data for a small curated subset is
  published.
- **`customer_id`:** `bigbox`
- **Staging assets:** `stg_bigbox__sales`, `stg_bigbox__calendar`, `stg_bigbox__prices`

## What they send

| File | One row is | Size |
|---|---|---|
| `sales_train_evaluation.csv` | One item in one store, with **one column per day** (`d_1` … `d_1941`) | 30,490 rows × 1,947 columns |
| `calendar.csv` | One day: date, weekday, Walmart week, events, SNAP days | 1,969 rows |
| `sell_prices.csv` | One item in one store for one week, with its price | 6.8M rows |

- **Dates:** 2011-01-29 to 2016-05-22 for sales. The calendar and prices run 28 days further.
- **Stores:** 10 (CA_1–4, TX_1–3, WI_1–3).
- **Items:** 3,049, in three categories: FOODS, HOBBIES, HOUSEHOLD.
- **Units:** real counts.

The replay script sends the wide file, minus the last 7 days, as the initial history dump. It then
sends those 7 days (`d_1935` … `d_1941`, 2016-05-16 to 05-22) as narrow daily files keyed by day
code, which need the calendar to become dates.

## Source columns

| Column | Meaning | Used for |
|---|---|---|
| `id` | `item_id` + `store_id` + `_evaluation` | Dropped: redundant |
| `item_id` | The product, e.g. `FOODS_3_090` = category, department, item | `product_id` |
| `dept_id`, `cat_id` | Department and category | `dim_product.category_path` |
| `store_id`, `state_id` | Store and its state | `dim_store` |
| `d_1` … `d_1941` | Units sold on that day | `units` |
| `d` (calendar) | Day code, the join key to the sales columns | Join |
| `date` (calendar) | The real date | `date` |
| `wm_yr_wk` (calendar, prices) | Walmart week number; weeks start on Saturday | Join to prices |
| `event_name_1/2`, `event_type_1/2` | Named events: Sporting, Cultural, National, Religious | `event_name` |
| `snap_CA/TX/WI` | Days SNAP food benefits can be used | Not used (no feature needs it yet) |
| `sell_price` | Average price of the item in that store that week | `price`, `is_promo` |

## Observations

**Most days are zero.** 68% of item-store-days have zero sales: FOODS 62%, HOUSEHOLD 72%, HOBBIES
77%. Over the last 90 days, FOODS is down to 47%. Many of these zeros aren't real "no demand" days.

**A missing price means the item wasn't on sale.** The price file has a row only for weeks an item
was on sale. Of 18.9M days with sales, none lack a price; of the zero-sales days, 31% do.

**Items launch partway through history.** 23,511 of 30,490 series start with zeros, for a median of
159 days. Example: `FOODS_1_056` at `WI_1` has 1,001 zero days with no price, then gets its first
price on 2013-10-26 and its first sale two days later. Kept as zeros, those days would make the item
look like it barely sells.

**Stores close on Christmas.** Every December 25, the whole chain sells 0 to 20 units. No other
chain-wide closure appears. Two single-store days fall below 10% of that store's usual volume:
- `WI_1` on 2011-02-02: 2 units against a typical day of 2,664.
- `TX_2` on 2015-03-24: 131 units against 3,651.

Both are years before the recent period that gets served.

**Stockouts are hidden in the zeros.** There is no inventory or stock status, so stockouts are never
observed directly. But among high-volume FOODS series (5+ units a day over the last 90 days):
- **6.4% of days are zero, against about 0.1% expected by chance.**
- Two thirds of these series have at least one zero day.
- Zero streaks run up to 71 days.

**Events barely move FOODS sales on average.** 162 event days across all history. Average FOODS
sales on event days are within a few percent of normal days. National holidays are the exception,
dragged down by Christmas closures. The last 14 weeks of data (2016-02-16 to 05-22) contain no
national holidays, only:
- St Patrick's Day, Easter, Cinco de Mayo and Mother's Day (cultural);
- Lent, Purim End, Pesach End and Orthodox Easter (religious).

**Price cuts are rare and often temporary.**
- 1.2% of item-weeks are priced at least 10% below the item's highest price in the previous 8 weeks.
- There are 17,016 week-over-week cuts of 10% or more. 47.5% return to within 2% of the old price
  within 4 weeks. Those are promotions; the rest look like permanent markdowns.

**Enough high-volume FOODS series to curate from.** 1,166 FOODS series average at least 5 units a
day over the last 90 days, between 48 (CA_4) and 185 (WI_2) per store.

## Cleaning rules

1. **Unpivot.** Turn each day column into its own row: one row per item, store and day,
   59,181,090 rows in all. Done in DuckDB SQL; pandas runs out of memory on the wide file.
2. **Join the calendar** on `d` to get the date, weekday, week number and events.
3. **Drop `id`.** It's just `item_id` and `store_id` glued together.
4. **Join prices** on store, item and week. **A day with no price gets no row,** not zero units. This
   removes pre-launch zeros and periods when an item was off the shelf.
5. **December 25 gets no row:** the stores are closed.
6. **Identifiers.** `product_id` = `item_id`. `category_path` = `cat_id › dept_id`. `region` =
   `state_id`.
7. **Dates.** `date` = the calendar date, unchanged.
8. **Events.** `event_name` = `event_name_1`, plus `event_name_2` when present.
9. **Promotions.** A week priced at least 10% below the previous week's opens a possible
   promotion. It ends in the week the price returns to within 2% of the pre-cut price.
   - If that happens within 4 weeks, it was a promotion: `is_promo` is true on every day from the
     cut to the return, not just the first week.
   - If it doesn't, it was a permanent markdown: `is_promo` is false.
   - This can only be known in hindsight. While a cut is open and its 4 weeks haven't passed in the
     price data received so far, `is_promo` is null. The fact sheet then says "price cut, may be
     temporary", and the forecast treats the days as promo days.
   - Because later prices change earlier days' flags, each new price week means re-running the
     4 weeks before it (see [architecture](../architecture.md)).
10. **Unexplained zeros.** `is_unexplained_zero` is true when units are 0 and the item averaged at
    least 4.6 units over its previous 28 listed days. At that rate a zero day would happen by
    chance less than 1% of the time (Poisson).
    - During a long zero streak, the 28-day average falls, so flagging stops after a few weeks. By
      then the item is effectively gone.
11. **Not supplied.** `stockout_hours` and `discount_rate` are null.
12. **Serving scope.** The pipeline processes all categories; only FOODS series are served.

## How it feeds the forecast and summaries

- **Forecast history skips unexplained-zero days and promo days** (`skip_promo_days` = true; promos
  are rare enough that skipping costs little history). Days in a recent cut that isn't resolved
  yet (`is_promo` null) are skipped too.
- **The safety buffer is larger** (`service_level_z` = 1.65): shelf-stable FOODS keep, so an empty
  shelf costs more than extra stock.
- **Served subset:** one store per state (`CA_3`, `TX_2`, `WI_2`) with the same 20 FOODS items in
  each. They're the top sellers among the 67 items averaging at least 5 units a day in all three
  stores over the last 90 days.
- **The fact sheet carries** unexplained zero days, price changes, promo days, and events in the
  window and in the forecast week.
- **Summaries never mention stockouts.** They say "unexplained zero-sales days" instead, because
  stockouts are never observed.

## Limitations

- **Stockouts and inventory are never reported.** Unexplained zeros are an inference.
- **Prices are weekly averages,** so a 2-day sale shows up as a smaller weekly cut.
- **The data ends in 2016.** Dates are shown as they are, so the page says Big Box's data is as of
  2016-05-22.
- **The license** limits what can be published: only a curated excerpt, never raw files.

## Open questions for the customer

- Can you send stock status or on-hand inventory, so stockouts can be measured rather than inferred?
- Is there a list of store closures besides Christmas?
- Is there a promotion calendar, so planned promos can be forecast instead of inferred from prices?
