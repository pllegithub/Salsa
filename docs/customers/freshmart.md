# Fresh Mart: customer notes

How Fresh Mart's data arrives, what profiling found, and how staging cleans it into the
[canonical model](../../schema/README.md).

- **Source:** [FreshRetailNet-50K](https://huggingface.co/datasets/Dingdong-Inc/FreshRetailNet-50K)
  by Dingdong, an online fresh-grocery company in China. Licensed CC BY 4.0: credit it wherever the
  data is shown. Paper: [arXiv 2505.16319](https://arxiv.org/abs/2505.16319).
- **`customer_id`:** `freshmart`
- **Staging asset:** `stg_freshmart__sales`

## What they send

| | |
|---|---|
| Files | `train.parquet` (history) and `eval.parquet` (the next 7 days) |
| One row is | One store, one product, one day |
| Size | 50,000 store-product series × 97 days = 4.85M rows |
| Dates | 2024-03-28 to 2024-06-25 (train), 2024-06-26 to 2024-07-02 (eval) |
| Locations | 18 cities, 898 stores. The paper describes them as front warehouses for online delivery within about 3 km, not walk-in shops |
| Products | 865 perishable products. Median 50 per store (1 to 164) |

The replay script sends `train` as the initial history dump, then each `eval` day as its own daily
file.

## Source columns

| Column | Meaning | Used for |
|---|---|---|
| `city_id`, `store_id` | Encoded location ids. No store spans two cities | `dim_store` |
| `management_group_id` › `first_category_id` › `second_category_id` › `third_category_id` › `product_id` | Encoded category tree (7 › 32 › 84 › 233 › 865 values). A strict tree: every child has exactly one parent | `dim_product.category_path` |
| `dt` | Date as a string | `date` |
| `sale_amount` | Daily sales, multiplied by an undisclosed constant | `units` |
| `hours_sale` | 24 hourly sales values. Sums exactly to `sale_amount` | Profiling only |
| `stock_hour6_22_cnt` | Out-of-stock hours between 6:00 and 22:00 (0 to 16) | `stockout_hours` |
| `hours_stock_status` | 24 hourly flags, 1 = out of stock | Profiling only |
| `discount` | Price ratio: 1.0 = no discount, 0.9 = 10% off | `discount_rate`, `is_promo` |
| `holiday_flag` | "Holiday indicator" | Not used (see below) |
| `activity_flag` | "Activity indicator" | Not used (see below) |
| `precpt`, `avg_temperature`, `avg_humidity`, `avg_wind_level` | Daily weather, per store | Not used: no feature needs it |

## Observations

**Units.** Values are relative, not item counts: every value was multiplied by one secret constant.
Ratios between stores, products and days are valid; absolute amounts are not.
- Values come in steps of 0.1. The median day is 0.7, the mean 0.96, and 4.5% of days are zero.
- The busiest series averages 7.8 a day, so the scaling is global, not per series.

**Sales happen around the clock.** 897 of 898 stores have sales in every hour of the day. Sales peak
from 8:00 to 10:00, and 4.8% of sales fall outside 6:00–22:00 (0–9% per store). Weekends sell about
25% more than weekdays.

**Stockouts are common, and their pattern is coherent.**
- 44% of days have at least one out-of-stock hour, and 4% are out all 16 hours. 62% of series have
  at least one full-day stockout.
- `stock_hour6_22_cnt` equals the hourly flags summed over 6:00–21:59 on every one of the 4.85M
  rows. All rows have exactly 24 hours.
- The hourly flags follow a daily restocking cycle:
  - Stockouts build through the day, from 6% of items out at 6:00 to 41% at 21:00.
  - They carry overnight: 98% of items out at 21:00 are still out at 23:00.
  - They clear in the morning: 73% of items out all night are back in stock by 8:00.
- Flagged hours sell about a tenth as much as unflagged hours, at every hour of the day.
- The count's 6:00–22:00 window therefore excludes overnight hours. Those are mostly a carry-over of
  an evening stockout that's already counted, and they're the hours with the least demand.

**Stockouts hide demand.** Days with 8 or more stockout hours sell well below the item's average.
Short stockouts (1–7 hours) mark the opposite: busy days, selling 17% above average, because high
demand is what empties the shelf by evening.

**Discounts are the norm, not the exception.**

| Discount | Share of rows | Average sales |
|---|---|---|
| None | 48.6% | 0.84 |
| Under 5% | 6.8% | 1.34 |
| 5–10% | 9.4% | 0.85 |
| 10–20% | 18.7% | 0.94 |
| 20–40% | 14.1% | 1.20 |
| 40% or more | 2.1% | 1.68 |
| Exactly 100% (`discount_rate` = 1.0) | 0.4% | 15.13 |

- The average series has a 5%+ discount on 44% of its days, and 12% of series have one on 90% of
  their days.
- `activity_flag` disagrees with "discounted" on about 760k rows. Rows with the flag set but no
  discount sell less than rows with neither (0.58 vs 0.85), so its meaning is unclear.
- **The 17,339 rows that are 100% off (`discount_rate` = 1.0) are almost all two products: 267
  and 589.** Both sit in
  the same third-level category (184) and sell about 15 times a normal item. Almost none have
  `activity_flag` set (0.9%).
  - Product 267 is 100% off on 97% of its rows (12,339) and product 589 on 99.9% (4,846).
  - On their rare other days, both sell nothing.
  - They're listed in 181 stores on every date: 131 stores carry 267 and the other 50 carry 589.
    No store carries both.
  - In other words, these items are always 100% off: they look like **free items handed out with
    orders**, not products customers choose to buy. Their stockouts look like a daily giveaway
    allocation running out.
  - The other 154 rows at 100% off are scattered across six other products and look like
    data noise.

**`holiday_flag` means "non-working day".** It is set on 33 of 97 days: 27 of the 28 weekend
days, plus 6 weekdays during Qingming (Apr 4–5), Labor Day (May 1–3) and Dragon Boat Festival
(Jun 10). The one weekend day not flagged is Sunday 2024-04-07, a make-up working day for
Qingming. The other make-up working days (Apr 28, May 11) are still flagged. Those
holiday weekdays sell like normal weekdays (0.98 vs 0.93), not like weekends (1.21).

**Closures can't be seen directly.** 69 store-days have every product either unsold or out of stock
all 16 hours: a closure or a data outage. No date has more than 5% of stores with zero sales, so
there are no chain-wide closures.

## Cleaning rules

1. **Identifiers.** Ids become text. `region` = `city_<city_id>`. `category_path` joins the four
   category levels, broadest first.
2. **Dates.** `date` = `dt` converted to a real date, unchanged.
3. **Units.** `units` = `sale_amount`, labeled "relative units" everywhere.
4. **Stockouts.** `stockout_hours` = `stock_hour6_22_cnt`, as the source defines it. The hourly
   arrays are dropped after staging.
5. **Discount.** `discount_rate` = `1 - discount`, the fraction off.
6. **100%-off rows** (`discount_rate` = 1.0; the source's `discount = 0.0`). Kept.
   - Products that are 100% off on at least 90% of their days get `dim_product.is_giveaway` = true:
     today that's 267 and 589. They stay in the pipeline but are never served, evaluated or used as
     examples.
   - The few scattered 100%-off rows on other products are flagged as a data-quality issue.
7. **Promotions.** `is_promo` = `discount_rate >= 0.05`. Smaller discounts are too common and too
   small to count as promotions. `activity_flag` is not used, because its meaning is unclear.
8. **Events.** `event_name` comes from a lookup of the public holidays in the window: Qingming
   (2024-04-04 to 04-06), Labor Day (05-01 to 05-05) and Dragon Boat Festival (06-08 to 06-10).
   `holiday_flag` itself isn't carried, because it mostly repeats the weekday.
9. **Not supplied.** `price` and `is_unexplained_zero` are null.

## How it feeds the forecast and summaries

- **Forecast history skips days with 8 or more stockout hours,** because their sales understate demand.
- **Promo days are not skipped** (`skip_promo_days` = false): at 44% of days, skipping them would
  leave too little history.
- **The safety buffer is small** (`service_level_z` = 1.0): unsold perishables are waste.
- **The fact sheet carries** stockout hours and share, promo days with the item's own promo lift,
  and holidays in the window. Summaries may mention stockouts.
- **Served subset:** the 10 busiest stores (all in city 0), about 20 products each. That's the 10
  products all of them carry, plus each store's top sellers and deliberate eval cases, with no
  giveaway items.

## Limitations

- **Units are relative,** so order quantities are in relative units too.
- **History is short:** 97 days. There's no seasonality and each holiday appears once, so holiday
  effects can't be measured.
- **Overnight stockouts aren't counted** in `stockout_hours`.
- **There's no inventory on hand.** Recommendations cover expected demand, not units to buy.

## Open questions for the customer

- Are products 267 and 589 free items handed out with orders? Are their stockouts a daily giveaway
  limit?
- What does `activity_flag` mean, and why does it disagree with the discount?
- Can you share the scaling constant, or real unit counts for a sample, so quantities can be stated
  in real units?
