# EN-T02 · Registration cost and capacity

For the [first production project](spec.md), estimate **$0.40 per full month**
for one publisher key, plus usage. The solo owner controls both private
branches. Registration requires no GitHub plan upgrade. These incremental
USD list prices for `us-east-1` on 21 December 2026 exclude tax and assume
no application traffic, images, log messages or customer-managed keys.
This estimate authorises no purchase.

## Registration and ongoing use

| Item | Estimate and assumption |
|---|---|
| Actions | Standard public runners are free. Private runs share the account's [monthly compute allowance](https://docs.github.com/en/billing/concepts/product-billing/github-actions) of $12 on Free or $18 on Pro. A [standard two-core Linux x64 runner](https://docs.github.com/en/billing/reference/actions-runner-pricing) costs $0.006 per minute against that allowance. Include polling time and other private CI when checking the balance. |
| Publisher | [Secrets Manager](https://aws.amazon.com/secrets-manager/pricing/) charges $0.40 per secret per month, prorated hourly, plus $0.05 per 10,000 calls. [IAM](https://aws.amazon.com/iam/faqs/) adds no role fee. [AWS managed KMS keys](https://aws.amazon.com/kms/pricing/) have no storage charge. Check remaining request allowances. |
| Images | Empty [private ECR](https://aws.amazon.com/ecr/pricing/) storage and zero scans cost $0. Later storage is $0.10 per GB-month. [Basic scanning](https://aws.amazon.com/about-aws/whats-new/2024/08/new-version-amazon-ecr-basic-scanning/) is included. Check the registry's existing mode. [Inspector enhanced scanning](https://aws.amazon.com/inspector/pricing/) costs $0.09 per initial scan and $0.01 per rescan where continuous scanning applies. Leave shared scanning settings unchanged. |
| Logs | The empty [CloudWatch log group](https://aws.amazon.com/cloudwatch/pricing/) with 30-day retention incurs $0 for ingestion and storage. Allow for metered API calls beyond account allowances. |

For example, 20 private runner minutes and 100 Secrets Manager calls during
registration consume $0.12 of compute and $0.0005 in calls. With available
compute allowance, only the calls and prorated secret storage add to AWS usage.
A five-minute deployment with one secret read consumes $0.03 of compute and
$0.000005 in calls. These are illustrative volumes. Record actual usage privately
and count retained secrets even after a stopped registration.

## Capacity before granting access

[HCP Terraform Free](https://developer.hashicorp.com/terraform/cloud-docs/overview)
allows 500 managed resources across the organisation and one remote run at
a time. The [initial roots](../../templates/production/v1/initial/README.md)
account for 14 counted instances across 16 addresses after excluding two
`terraform_data` markers. Data sources are also excluded.

Use the current [organisation Usage report](https://developer.hashicorp.com/terraform/cloud-docs/overview/estimate-cost)
for `hcp_used`, including Dev and every other workspace. Record separately
reserved growth in `other_growth`. The [preflight](../../templates/production/v1/enrol.py)
reserves **42 more** for a new project. For an account missing the
GitHub issuer, budget **one** additional managed resource once across
all projects, for 43 total additions through the first demonstration.
Recheck usage after that separate window. Include the issuer in
`other_growth` only until the usage report counts it. The [inventory](../../templates/production/v1/inventory.py)
includes 16 GitHub variables, 15 IAM resources, seven HCP resources, the
secret and its version. Add one ECR repository and one log group. If
resuming an interrupted registration, reserve the outstanding portion
separately in `other_growth` without counting existing resources twice.

Stop if usage is unknown or the projected peak exceeds 500. Serialise
remote runs. Verify AWS quotas and the approved project allocation
separately. Record the usage timestamp, projected peak, billing assumptions
and project owner review in the private registration.
