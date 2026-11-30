"""Dagster pipeline, run locally: staging, canonical model, marts, summaries, publish.

The only component that writes to Postgres. Also holds the replay script that plays the
customers by sending files to the S3 landing zone.
"""
