# pipeline

The Dagster project, run locally. It reads the customers' files from the S3 landing zone, stages
each customer separately, builds the canonical model and the marts (forecast, order
recommendation, fact sheets, backtest), generates the LLM summaries, and publishes the serving
tables to Postgres. It is the only component that writes to Postgres.

Also holds the replay script that plays the customers by sending files to the landing zone.

Status: **planned**.
