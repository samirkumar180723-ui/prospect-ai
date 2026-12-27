"""Industry knowledge base used by the deterministic mock LLM provider.

The mock provider must produce *plausible, structured* output offline (no API
key, no network) so tests and demos run anywhere. It is explicitly labelled
``mock`` in every generated row — it is a stand-in for a real model, not a
claim of real research.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class IndustryProfile:
    key: str
    keywords: tuple[str, ...]
    offerings: list[str] = field(default_factory=list)
    target_customers: str = ""
    pains: list[dict] = field(default_factory=list)  # [{title, detail}]
    signals: list[str] = field(default_factory=list)
    angle: str = ""
    icp_match: bool = False  # matches the default ICP target industries


PROFILES: list[IndustryProfile] = [
    IndustryProfile(
        key="saas",
        keywords=("saas", "software", "platform", "cloud", "developer tool"),
        offerings=["a multi-tenant SaaS platform", "usage-based pricing tiers", "an integration marketplace"],
        target_customers="mid-market operations and engineering teams",
        pains=[
            {"title": "Long research time per account", "detail": "AEs spend 1-2 hours per target account reading websites and job boards before writing a single email."},
            {"title": "Inconsistent lead qualification", "detail": "Each rep has a private definition of a good lead, so pipeline quality swings between quarters."},
            {"title": "Low reply rates on outbound", "detail": "Sequences lead with the product, not with the prospect's specific situation, so replies are rare."},
        ],
        signals=[
            "Posted 4+ SDR/AE roles in the last quarter, suggesting an outbound push",
            "Launched a new enterprise tier, indicating a move upmarket",
            "Blog content shifted to pipeline-metrics themes",
        ],
        angle="Lead with the research bottleneck: the hours an AE loses per account before the first touch.",
        icp_match=True,
    ),
    IndustryProfile(
        key="fintech",
        keywords=("fintech", "payment", "bank", "financ", "lending", "insurtech"),
        offerings=["a payments API", "compliance tooling for regulated markets", "white-label financial products"],
        target_customers="regulated financial institutions and fintech scale-ups",
        pains=[
            {"title": "Compliance-heavy research", "detail": "Prospect research must account for licences and jurisdictions, which makes manual research even slower."},
            {"title": "Narrow total addressable market", "detail": "Only a subset of financial institutions fit the product, so precision in targeting matters more than volume."},
            {"title": "Long, multi-stakeholder deals", "detail": " Deals involve risk, legal and product; reps lose track of which accounts to keep nurturing."},
        ],
        signals=[
            "Recent licence approval opens a new market segment",
            "Hiring enterprise sales leadership",
            "Announced a partnership with a tier-1 bank",
        ],
        angle="Position fit-scoring as a way to protect a finite, regulated pipeline.",
        icp_match=True,
    ),
    IndustryProfile(
        key="logistics",
        keywords=("logist", "supply chain", "freight", "shipping", "3pl", "warehouse"),
        offerings=["freight brokerage services", "a warehouse management platform", "last-mile delivery tooling"],
        target_customers="shippers, freight forwarders and mid-market 3PLs",
        pains=[
            {"title": "Relationship-driven sales", "detail": "Books of business live in spreadsheets and veterans' heads; new reps take quarters to ramp."},
            {"title": "Fragmented prospect data", "detail": "Lane data, carrier data and firmographics sit in different systems, so enrichment is manual."},
            {"title": "Margin pressure", "detail": "Compressed freight margins make wasted outreach expensive; every account must be qualified before a rep invests time."},
        ],
        signals=[
            "Opened a new distribution hub, expanding capacity",
            "Announced an ESG / emissions-reporting initiative",
            "Posted multiple carrier-sales roles",
        ],
        angle="Anchor on ramp time: systematise the tribal knowledge before the veterans retire.",
        icp_match=True,
    ),
    IndustryProfile(
        key="manufacturing",
        keywords=("manufactur", "industrial", "equipment", "machinery", "production"),
        offerings=["custom machinery", "industrial components", "an equipment-maintenance platform"],
        target_customers="OEMs and mid-market industrial manufacturers",
        pains=[
            {"title": "Long sales cycles", "detail": "Capital-equipment deals run 6-18 months, so neglected follow-ups quietly kill the pipeline."},
            {"title": "Sales still on paper", "detail": "Quoting and lead tracking happen over email and spreadsheets, with no pipeline visibility."},
            {"title": "Retiring sales talent", "detail": "Senior reps are retiring and taking decades of account knowledge with them."},
        ],
        signals=[
            "Investment announced in digitalisation / Industry 4.0",
            "New export market entry",
            "Hiring commercial roles for the first time in years",
        ],
        angle="Lead with pipeline visibility: nothing is tracked, so forecasts are guesses.",
        icp_match=True,
    ),
    IndustryProfile(
        key="healthtech",
        keywords=("health", "med", "clinic", "hospital", "patient", "dental"),
        offerings=["a patient-scheduling platform", "clinical workflow software", "remote-monitoring devices"],
        target_customers="clinics, hospital groups and care providers",
        pains=[
            {"title": "Long compliance vetting", "detail": "Every prospect must be pre-vetted for HIPAA/GDPR exposure before outreach even starts."},
            {"title": "Administrative overload", "detail": "Care staff drown in admin, so vendor outreach that isn't sharply relevant gets ignored."},
            {"title": "Fragmented buying committees", "detail": "Clinical, IT and finance all sign off; reps need account research that maps stakeholders."},
        ],
        signals=[
            "Opened two new clinic locations",
            "Posted roles for practice-growth or patient-acquisition",
            "Announced a telehealth expansion",
        ],
        angle="Emphasise the research-heavy, compliance-aware prospecting motion.",
        icp_match=True,
    ),
    IndustryProfile(
        key="ecommerce",
        keywords=("ecommerce", "e-commerce", "retail", "d2c", "marketplace", "shop"),
        offerings=["a D2C storefront", "marketplace management tooling", "a returns-optimisation platform"],
        target_customers="online brands and multi-channel retailers",
        pains=[
            {"title": "Noisy, crowded market", "detail": "Every vendor emails the same list of growing brands; generic outreach is invisible."},
            {"title": "Seasonal buying windows", "detail": "Outreach mistimed against season cycles lands dead; reps need signal-driven timing."},
            {"title": "Lean teams", "detail": "Small commercial teams have no analyst to score accounts, so everything gets treated equally."},
        ],
        signals=[
            "New market category launched on the storefront",
            "Series A/B growth round announced",
            "Posted growth/marketing roles with revenue targets",
        ],
        angle="Lead with signal-driven timing: reach brands at the exact moment they expand.",
        icp_match=True,
    ),
    IndustryProfile(
        key="insurance",
        keywords=("insurance", "broker", "underwriting", "claims"),
        offerings=["commercial lines brokerage", "an underwriting platform", "claims-automation software"],
        target_customers="regional brokerages and specialty insurers",
        pains=[
            {"title": "Referral-dependent growth", "detail": "Growth leans on referrals and renewals; proactive prospecting muscle is underdeveloped."},
            {"title": "Data scattered across book systems", "detail": "Account enrichment requires stitching together multiple legacy systems."},
            {"title": "Producer ramp time", "detail": "New producers take a year to build a book because research knowledge is not systematised."},
        ],
        signals=["Opened an office in a new region", "Hired commercial producers", "Announced a specialty practice launch"],
        angle="Position systematic prospecting as a complement to referral growth.",
    ),
    IndustryProfile(
        key="education",
        keywords=("education", "edtech", "learn", "school", "university", "training"),
        offerings=["a learning-management platform", "corporate training content", "student-success analytics"],
        target_customers="K-12 districts, universities and corporate L&D teams",
        pains=[
            {"title": "Committee purchasing", "detail": "Purchases need finance, IT and academic sign-off; reps need full stakeholder maps per account."},
            {"title": "Seasonal budget cycles", "detail": "Fiscal-year timing means missed windows cost a full year."},
            {"title": "Understaffed outreach", "detail": "Small business-development teams cannot research every district or institution manually."},
        ],
        signals=["Grant funding announced", "New programme launch", "Technology modernisation RFP published"],
        angle="Anchor on budget-window timing: reach institutions when funds are unallocated.",
    ),
    IndustryProfile(
        key="energy",
        keywords=("energy", "solar", "renewab", "utility", "power"),
        offerings=["commercial solar installations", "an energy-monitoring platform", "grid-services software"],
        target_customers="commercial energy consumers and renewable developers",
        pains=[
            {"title": "Project-based pipeline", "detail": "Development pipelines are tracked in spreadsheets; follow-ups on long projects get lost."},
            {"title": "Technical buyers", "detail": "Outreach must be credible to engineers, which raises the research bar per account."},
            {"title": "Regional market differences", "detail": "Incentive schemes differ by state and country, complicating qualification."},
        ],
        signals=["New incentive programme announced in their region", "PPA signed, indicating expansion", "Hired project-development leads"],
        angle="Lead with credible, research-backed outreach for technical buyers.",
    ),
    IndustryProfile(
        key="hr",
        keywords=("hr", "recruit", "staffing", "talent", "people"),
        offerings=["an applicant-tracking system", "staffing services", "people-analytics software"],
        target_customers="in-house talent teams and staffing agencies",
        pains=[
            {"title": "Volume without signal", "detail": "Recruiters have volume targets but no account-level signal to prioritise."},
            {"title": "High turnover of accounts", "detail": "Client churn forces constant re-prospecting with no systematic pipeline."},
            {"title": "Generic outreach", "detail": "Candidate experience leaks into client outreach tone and hurts reply rates."},
        ],
        signals=["Opened a new specialism", "Posted sales/BD roles", "Announced a funding or expansion round"],
        angle="Position scored, signal-based prospecting for high-volume teams.",
    ),
    IndustryProfile(
        key="legal",
        keywords=("legal", "law", "attorney", "counsel"),
        offerings=["legal-services firms", "practice-management software", "contract-review tooling"],
        target_customers="mid-size law firms and in-house legal teams",
        pains=[
            {"title": "Business development is taboo", "detail": "Partners dislike 'sales'; outreach must be research-led and personal, never volume."},
            {"title": "Practice-area nuance", "detail": "Qualification requires understanding practice areas, which generic tools miss."},
            {"title": "Referral-heavy market", "detail": "Firms rely on referrals and do minimal systematic pipeline work."},
        ],
        signals=["New practice group opened", "Partner hire from a larger firm", "Office expansion announced"],
        angle="Emphasise quiet, research-led BD that fits a partnership culture.",
    ),
    IndustryProfile(
        key="property",
        keywords=("property", "real estate", "construction", "facilit"),
        offerings=["property-management services", "a CRE analytics platform", "construction project software"],
        target_customers="property managers, developers and construction firms",
        pains=[
            {"title": "Relationship-led market", "detail": "Deals follow long relationships; systematic prospecting is rare and slow to adopt."},
            {"title": "Fragmented ownership data", "detail": "Ownership and project data are scattered across registries and press releases."},
            {"title": "Slow cycles", "detail": "Project timelines run years; without reminders, follow-ups fall through the cracks."},
        ],
        signals=["New development announced", "Permit filings published", "Hired asset-management roles"],
        angle="Anchor on long-cycle follow-up discipline across years-long projects.",
    ),
    IndustryProfile(
        key="agriculture",
        keywords=("agri", "farm", "crop", "agritech"),
        offerings=["precision-agriculture hardware", "crop-trading services", "a farm-management platform"],
        target_customers="commercial farms, cooperatives and ag-input suppliers",
        pains=[
            {"title": "Seasonal sales windows", "detail": "Buying happens in tight seasonal windows; mistimed outreach waits a full season."},
            {"title": "Distrust of software", "detail": "Skeptical buyers require credible, locally relevant messaging."},
            {"title": "Sparse account data", "detail": "Farm firmographics are hard to source, so enrichment effort per account is high."},
        ],
        signals=["Harvest expansion announced", "Equipment investment reported", "Co-op partnership formed"],
        angle="Lead with season-aware timing and locally credible research.",
    ),
    IndustryProfile(
        key="food",
        keywords=("food", "beverage", "restaurant", "catering", "cpg"),
        offerings=["specialty food brands", "distribution services", "restaurant-group operations"],
        target_customers="food brands, distributors and multi-location operators",
        pains=[
            {"title": "Distributor-gated market", "detail": "Access to buyers runs through distributors; direct outreach needs sharp targeting."},
            {"title": "Thin margins", "detail": "Marketing/sales spend must be surgical to be affordable."},
            {"title": "Fragmented prospects", "detail": "Thousands of small operators; no systematic account list exists."},
        ],
        signals=["Retail listing won", "New production facility", "Posted national-sales roles"],
        angle="Position surgical, list-based prospecting for a distributor-gated market.",
    ),
    IndustryProfile(
        key="services",
        keywords=("account", "consult", "professional services", "agency"),
        offerings=["accounting services", "management consulting", "a boutique agency"],
        target_customers="SMB and mid-market clients",
        pains=[
            {"title": "Founder-led sales", "detail": "Partners sell between client work; pipeline gets attention only in slow months."},
            {"title": "Referral dependence", "detail": "Growth relies on word of mouth, making revenue lumpy."},
            {"title": "No CRM discipline", "detail": "Follow-ups live in inboxes; warm leads go cold silently."},
        ],
        signals=["Opened a new service line", "Hired business-development staff", "Published thought-leadership content push"],
        angle="Anchor on systematic, partner-friendly pipeline habits.",
    ),
    IndustryProfile(
        key="generic",
        keywords=(),
        offerings=["a B2B product or service"],
        target_customers="other businesses in their segment",
        pains=[
            {"title": "Manual prospect research", "detail": "Account research before outreach is slow and inconsistent across the team."},
            {"title": "Gut-feel qualification", "detail": "No shared scoring standard for what makes a good-fit lead."},
            {"title": "Forgotten follow-ups", "detail": "Next steps are not tracked, so warm interest cools down."},
        ],
        signals=["Hiring for commercial roles", "Website refresh or repositioning", "Recent expansion announcement"],
        angle="Lead with the cost of unqualified, untracked outbound effort.",
    ),
]


def match_profile(industry: str | None) -> IndustryProfile:
    """Best-effort keyword match of a free-text industry to a profile."""
    text = (industry or "").lower()
    for profile in PROFILES:
        if profile.key == "generic":
            continue
        if any(kw in text for kw in profile.keywords):
            return profile
    return next(p for p in PROFILES if p.key == "generic")


def match_size_band(size: str | None) -> bool:
    """True when the size band falls inside the mid-market target range."""
    text = (size or "").lower()
    return any(band.lower() == text for band in ("51-200", "201-500", "501-1000", "1001-5000")) or (
        any(d in text for d in ("200", "500", "1000")) and "10-50" not in text and "1-10" not in text
    )
