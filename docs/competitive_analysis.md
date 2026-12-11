# SiteGuard vs existing solutions

## The closest product: Intenseye
Intenseye is an AI EHS platform. It runs computer vision on a facility's existing CCTV cameras
(or its own devices) to detect unsafe acts and conditions in real time, including missing hard
hats and reflective vests. It is priced per camera per year, and markets privacy by design
(no facial recognition). Sources: Intenseye product and pricing pages, and analyst coverage.

## Where SiteGuard is better for our user
Our user is the HSE officer of a mid-size Dubai contractor who audits several changing
construction sites a day on foot.

| Need of the Dubai HSE officer | Camera-based monitoring (Intenseye) | SiteGuard |
|---|---|---|
| Works on a site with no fixed cameras, where the work moves floor by floor | Needs camera coverage of each work area | Uses phone photos from the walk-around the officer already does |
| Low cost for a mid-size contractor | Per camera, per year | Per photo; free plan of 500 photos a month; nothing to install |
| UAE-specific compliance | General safety rules | UAE midday-break window checked from the capture time; every finding cites a Dubai/UAE rule ID or the company's own uploaded HSE policy (Foundry file search) |
| From finding to paperwork | Alerts, dashboards, EHS modules | Officer confirms each finding → corrective action with owner and due date → AI-drafted, officer-approved PDF audit report the same day |
| Trust in the AI | Vendor-reported performance | Precision and recall measured and shown in the product: a labelled benchmark, plus live precision/recall from the company's own confirm/reject decisions and officer-added "missed" issues |
| Worker privacy | Privacy by design, continuous video | No continuous recording at all; only photos the officer takes; faces blurred and GPS removed before storage |

## Where Intenseye is stronger (we say so on demo day)
- **Real-time, continuous detection.** SiteGuard only sees the moments an officer photographs.
- **Breadth of detection** (many PPE types, vehicles, area rules), and a mature enterprise product.

**Positioning:** SiteGuard is the walk-around audit copilot for changing construction sites.
Camera platforms suit fixed facilities, and the two can complement each other.

## Other alternatives
- **Paper or spreadsheet checklist:** our measured baseline (docs/baseline_protocol.md). SiteGuard is
  compared against it on minutes per audit, minutes per report, and detection precision/recall.
- **Generic chat with a vision model:** no rule citations, no tenant data, no workflow, no human
  sign-off, no measured accuracy.
