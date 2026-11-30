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
on demand. It builds with `sam build`, deploys the `salsa` stack, syncs `web/` to the site bucket,
invalidates CloudFront, and checks that `https://<distribution>/api/health` returns the row.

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
   `sub` = `repo:<owner>/<repo>:ref:refs/heads/main`. It deploys the stack (CloudFormation, the
   SAM artifact bucket, Lambda, IAM roles, EC2 security groups and an ingress rule on the RDS
   security group, S3, CloudFront, CloudWatch Logs), reads the password secret
   (`secretsmanager:GetSecretValue` on that ARN), syncs the site bucket and creates CloudFront
   invalidations.
2. **Database.** From a host inside the VPC, run [`db/bootstrap.sql`](db/bootstrap.sql) as the
   master user, choosing the two passwords; the command is at the top of the file.
3. **Password secret.** Store the `salsa_reader` password as a plain-text secret:
   `aws secretsmanager create-secret --name salsa/db-reader-password --secret-string '<password>'`.
4. **GitHub settings.** Add the variable and secrets above.

### By hand

With credentials for the account, from `infra/`:

```sh
sam build
sam deploy --region <region> --parameter-overrides VpcId=<vpc-id> SubnetIds=<subnet-id>,<subnet-id> \
  RdsSecurityGroupId=<sg-id> DbHost=<rds-endpoint> DbReaderPasswordSecretArn=<secret-arn>
```

CloudFormation resolves the password from Secrets Manager while deploying, so a changed password
reaches the Lambda on the next deploy.
