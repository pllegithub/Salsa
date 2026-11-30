# web

The static page, served from S3 through CloudFront: pick a chain, store, product and window to see
the sales chart, the recommended order and the summary, plus the store's top items needing action.

Status: **walking skeleton**. `index.html` calls `/api/health` and shows the database, role and
server time it returns. It's plain HTML and JavaScript with no build step; the deploy workflow syncs
this folder (except this README) to the site bucket.
