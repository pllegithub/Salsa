# infra

Deployment: the SAM template for the Lambdas, the static site and CloudFront, and the IAM roles.
GitHub Actions workflows live in `.github/workflows/`.

Status: **walking skeleton**. The page and `GET /api/health` deploy; the MCP server doesn't yet.

| File | What it holds |
|---|---|
| `template.yaml` | The `salsa` stack: the API Lambda in the RDS instance's VPC with its role and security group, the RDS ingress rule, the site bucket, and one CloudFront distribution serving the page and `/api/*` |
| `samconfig.toml` | `sam build` and `sam deploy` settings |
| `db/bootstrap.sql` | Creates the `salsa` database, the `salsa_reader` role (API, MCP server) and the `salsa_writer` role (pipeline) |

The Lambda's runtime dependencies are pinned in [`src/requirements.txt`](../src/requirements.txt).

## Deploy

[`.github/workflows/deploy.yml`](../.github/workflows/deploy.yml) runs on every push to `main` and
on demand. It looks up the password secret's current version, builds with `sam build`, deploys
the `salsa` stack, syncs `web/` to the site bucket, invalidates CloudFront, and checks that
`https://<distribution>/api/health` returns the row.

It reads these repository settings:

| Name | Kind | Value |
|---|---|---|
| `AWS_REGION` | variable | Region of the RDS instance, such as `us-east-1` |
| `AWS_DEPLOY_ROLE_ARN` | secret | IAM role the workflow assumes through GitHub OIDC |
| `VPC_ID` | secret | VPC of the RDS instance |
| `SUBNET_IDS` | secret | Private subnets of that VPC, comma-separated |
| `RDS_SECURITY_GROUP_ID` | secret | Security group of the RDS instance |
| `DB_HOST` | secret | Endpoint address of the RDS instance |
| `DB_READER_PASSWORD_SECRET_ARN` | secret | Secrets Manager secret whose plain-text value is the `salsa_reader` password |

### Before the first deploy

1. **Deploy role.** An IAM role that trusts the account's `token.actions.githubusercontent.com`
   OIDC provider, with `aud` = `sts.amazonaws.com` and
   `sub` = `repo:<owner>/<repo>:ref:refs/heads/main`. It needs:
   - **`sam deploy`:** CloudFormation on the `salsa` stack and SAM's
     `aws-sam-cli-managed-default` stack, the SAM artifact bucket, and create, update and delete
     on every resource in the template: Lambda functions, permissions and function URLs, IAM
     roles (including `iam:PassRole` on the API role), EC2 security groups and an ingress rule on
     the RDS security group, the S3 site bucket and its policy, CloudFront distributions and
     origin access controls, and CloudWatch Logs log groups.
   - **The password secret, on its ARN:** `secretsmanager:DescribeSecret` (the workflow reads the
     current version id) and `secretsmanager:GetSecretValue` (CloudFormation resolves the
     password).
   - **Stack outputs:** `cloudformation:DescribeStacks`.
   - **The site bucket:** `s3:ListBucket` on the bucket, `s3:PutObject` and `s3:DeleteObject` on
     its objects (`aws s3 sync --delete`).
   - **The distribution:** `cloudfront:CreateInvalidation` and `cloudfront:GetInvalidation`
     (waiting for the invalidation to finish).
2. **Lambda concurrency.** The API reserves 5 concurrent executions, and Lambda keeps at least 10
   unreserved, so the account's "Concurrent executions" quota in the region must be at least 15.
   The default is 1,000, but new accounts can start at 10. Check it with
   `aws lambda get-account-settings --query AccountLimit.ConcurrentExecutions`, and request an
   increase in Service Quotas if it is lower.
3. **Database.** From a host inside the VPC, run [`db/bootstrap.sql`](db/bootstrap.sql) as the
   master user, choosing the two passwords; the command is at the top of the file.
4. **Password secret.** Store the `salsa_reader` password as a plain-text secret:
   `aws secretsmanager create-secret --name salsa/db-reader-password --secret-string '<password>'`.
5. **GitHub settings.** Add the variable and secrets above.

### By hand

With credentials for the account, from `infra/`:

```sh
aws secretsmanager list-secret-version-ids --secret-id <secret-arn> \
  --query "Versions[?contains(VersionStages, 'AWSCURRENT')].VersionId" --output text
sam build
sam deploy --region <region> --parameter-overrides VpcId=<vpc-id> SubnetIds=<subnet-id>,<subnet-id> \
  RdsSecurityGroupId=<sg-id> DbHost=<rds-endpoint> DbReaderPasswordSecretArn=<secret-arn> \
  DbReaderPasswordVersionId=<version-id>
```

The first command prints the secret's current version id.

### Changing the password

CloudFormation resolves the password from the secret version named by `DbReaderPasswordVersionId`
while deploying. To change it, set the new password on the `salsa_reader` role, store it with
`aws secretsmanager put-secret-value --secret-id <secret-arn> --secret-string '<password>'`
(which makes it the `AWSCURRENT` version), then deploy: the workflow passes the new version id, so
the Lambda gets the new password. Until that deploy, `/api/health` fails to authenticate.
