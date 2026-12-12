# SiteGuard on Azure: monthly cost estimate

Prices are Microsoft's list prices in US dollars for East US, pay-as-you-go, from the Azure Retail Prices API on 12 Dec 2026. Token use was measured on a live run. Re-check the prices in the [Azure pricing calculator](https://azure.microsoft.com/en-us/pricing/calculator/) before quoting them.

## AI cost per photo: measured

We ran 5 benchmark photos through the full Foundry agent run: vision, heat rule, rule search, logging incidents and the final reply. We then read the token totals for the gpt-5.2 deployment from Azure Monitor:

| | 5 photos | Per photo | gpt-5.2 Global Standard price | Cost per photo |
|---|---|---|---|---|
| Input tokens | 76,549 | ~15,300 | $1.75 / 1M | $0.027 |
| Output tokens | 4,015 | ~800 | $14.00 / 1M | $0.011 |
| **Total** | | | | **≈ $0.04** |

- Each photo took 20–28 seconds end to end. The vision step alone uses about 1,050 tokens. Most of the input is the agent's instructions, tool results and retrieved rules, carried across the turns of the agent loop.
- This is an upper bound. Repeated instructions may be billed at the cached-input price ($0.175 / 1M), which would make it cheaper.
- **Report drafting** (the report-writer agent, once per audit) was not measured. It's a single call with no tools, so we estimate it at **≤ $0.03 per report**.

## Monthly cost: one company, 500 photos a month (the free-plan quota)

Assumes about 20 audits of 25 photos each, using the sizes in `infra/deploy.sh`.

| Service | Size | How it's priced | Per month |
|---|---|---|---|
| **Azure AI Foundry: gpt-5.2 tokens** | 500 photos + 20 reports | measured above | **~$20** |
| Foundry Agent Service | 2 agents, prompt agents | no charge beyond model tokens | $0 |
| Foundry vector stores (file search) | rule library + company policies, well under 1 GB | $0.10 / GB / day after 1 GB free | $0 |
| Azure Container Apps | web + worker, 1 vCPU / 2 GiB each, 1 replica always on | idle $0.000003 / vCPU-s and / GiB-s, active $0.000024 / vCPU-s; monthly free grant | ~$49 |
| PostgreSQL Flexible Server | Burstable B1ms + 32 GB storage | $0.017 / hour + $0.115 / GB-month | ~$16 |
| Container Registry | Basic | $0.1666 / day | ~$5 |
| Blob + Queue Storage | ~10 GB of blurred photos and PDFs | $0.0208 / GB-month + operations | <$1 |
| Key Vault | Standard, a few thousand operations | $0.03 / 10K operations | <$0.10 |
| Application Insights / Log Analytics | under the free monthly data allowance | per GB after the free allowance | ~$0 |
| **Total** | | | **≈ $90 / month** |

That is about **$0.18 per photo all-in** at 500 photos a month, of which **$0.04 is AI**. Most of the cost is fixed infrastructure that's shared as more companies join.

## How it scales, and how to cut it

| Scenario | AI | Infrastructure | Total | Per company |
|---|---|---|---|---|
| 1 company, 500 photos | ~$20 | ~$70 | **~$90** | $90 |
| 10 companies, 5,000 photos | ~$200 | ~$75 | **~$275** | ~$28 |
| Lean setup: 0.5 vCPU / 1 GiB apps, web scales to zero | ~$20 | ~$35 | **~$55** | $55 |

- **Ceiling for Container Apps:** if both apps were busy 24/7 at 1 vCPU, they would cost about $150 a month. In practice they're idle most of the time.
- **Lower AI cost:** the Batch API halves token prices ($0.875 in / $7 out per 1M) for audits that don't need results within minutes. A smaller Foundry model could also do the vision step, if Foundry Evaluations show accuracy holds.
- **For comparison:** camera-based monitoring is priced per camera per year. SiteGuard's AI cost scales with photos audited, at about 4 cents each.

## Estimator and pricing links

| What | Link |
|---|---|
| Azure pricing calculator (build the full estimate here) | https://azure.microsoft.com/en-us/pricing/calculator/ |
| Foundry Models / Azure OpenAI (gpt-5.2 tokens) | https://azure.microsoft.com/en-us/pricing/details/azure-openai/ |
| Foundry Agent Service (agents, file search storage) | https://azure.microsoft.com/en-us/pricing/details/foundry-agent-service/ |
| Azure Container Apps | https://azure.microsoft.com/en-us/pricing/details/container-apps/ |
| Azure Database for PostgreSQL Flexible Server | https://azure.microsoft.com/en-us/pricing/details/postgresql/flexible-server/ |
| Blob Storage | https://azure.microsoft.com/en-us/pricing/details/storage/blobs/ |
| Queue Storage | https://azure.microsoft.com/en-us/pricing/details/storage/queues/ |
| Key Vault | https://azure.microsoft.com/en-us/pricing/details/key-vault/ |
| Container Registry | https://azure.microsoft.com/en-us/pricing/details/container-registry/ |
| Azure Monitor (Application Insights, Log Analytics) | https://azure.microsoft.com/en-us/pricing/details/monitor/ |
| Azure Retail Prices API (where these numbers came from) | https://learn.microsoft.com/en-us/rest/api/cost-management/retail-prices/azure-retail-prices |

**To reproduce this in the calculator:** add Azure OpenAI (gpt-5.2, Global, 7.7M input and 0.4M output tokens a month), Container Apps (consumption, 2 apps), Azure Database for PostgreSQL (Flexible Server, Burstable B1ms, 32 GB), Storage Accounts, Container Registry (Basic) and Key Vault. Pick the East US region.
