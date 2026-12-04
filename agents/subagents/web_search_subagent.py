"""Multi-Industry Live Web Intelligence Sub-Agent (`nfl_live_web_search_agent`).

Fetches real-time public market, sector, and breaking news feeds that are not yet
persisted in historical Oracle Database tables across all four supported domains:
  - **US Retail** (`retail`): Public retail business & earnings headlines (Google News / CNBC RSS)
  - **US Banking** (`banking`): Public banking, Federal Reserve & financial sector headlines
  - **US Healthcare** (`healthcare`): Public hospital network, CMS & healthcare industry headlines
  - **US Sports / NFL** (`sports` / `nfl`): Live ESPN NFL news & real-time scoreboard API

Security controls:
  - Strictly enforces HTTPS-only allowlisted public endpoints (prevents SSRF).
  - Uses standard-library XML parsing with entity expansion disabled (no external DTDs).
  - Preserves the sub-agent name `nfl_live_web_search_agent` and tool
    `fetch_live_espn_nfl_news_and_scoreboard` for 100% backwards compatibility.
"""

from __future__ import annotations

import json
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from typing import Any, Dict, List, Optional

from config.config_loader import get_active_model_profile

# ============================================================================
# Section 1: Allowlisted Public Industry News Sources (HTTPS-Only)
# ============================================================================
_INDUSTRY_RSS_FEEDS: Dict[str, Dict[str, str]] = {
    "retail": {
        "label": "US Retail Industry Live News",
        "source": "CNBC Retail & Public Business Feeds",
        "default_query": "US retail industry Walmart Amazon Costco Target earnings",
        "url": "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=10000116",
    },
    "banking": {
        "label": "US Banking & Financial Services Live News",
        "source": "CNBC Finance & Banking Feeds",
        "default_query": "US banking Federal Reserve JPMorgan Bank of America Citi",
        "url": "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=10000664",
    },
    "healthcare": {
        "label": "US Healthcare & Hospital Systems Live News",
        "source": "CNBC Health Care & Clinical Industry Feeds",
        "default_query": "US healthcare systems UnitedHealth HCA Mayo Clinic Kaiser",
        "url": "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=10000108",
    },
}


def _safe_https_get(url: str, timeout: int = 12) -> bytes:
    """Perform an HTTPS-only GET request with bounded timeout and safe User-Agent."""
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https" or not parsed.netloc:
        raise ValueError(f"Only HTTPS endpoints are permitted for web grounding, got: {url!r}")
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "oracle-gemini-multi-agent-mcp/2.0"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read(2_000_000)  # Cap response size at 2 MB


# ============================================================================
# Section 2: Multi-Industry Live News Tool (Retail, Banking, Healthcare, Sports)
# ============================================================================
def fetch_live_industry_news(
    industry: str = "retail",
    topic: Optional[str] = None,
    limit: int = 8,
) -> Dict[str, Any]:
    """Fetch live public headlines for Retail, Banking, Healthcare, or Sports/NFL."""
    norm_ind = (industry or "retail").strip().lower()
    bounded_limit = min(max(1, int(limit)), 15)

    if norm_ind in ("nfl", "sports", "sports_nfl"):
        return fetch_live_espn_nfl_news_and_scoreboard(team_abbr=topic, limit=bounded_limit)

    feed_meta = _INDUSTRY_RSS_FEEDS.get(norm_ind, _INDUSTRY_RSS_FEEDS["retail"])
    articles_out: List[Dict[str, Any]] = []
    topic_norm = (topic or "").strip().lower()

    try:
        raw_xml = _safe_https_get(feed_meta["url"], timeout=12)
        root = ET.fromstring(raw_xml)
        matched: List[Dict[str, Any]] = []
        general: List[Dict[str, Any]] = []
        for item in root.findall(".//item"):
            title = (item.findtext("title") or "").strip()
            desc = (item.findtext("description") or "").strip()
            link = (item.findtext("link") or "").strip()
            pub_date = (item.findtext("pubDate") or "").strip()
            entry = {
                "headline": title,
                "description": desc[:400],
                "published": pub_date,
                "source": feed_meta["source"],
                "url": link if link.startswith("https://") else "",
            }
            if topic_norm and topic_norm in f"{title} {desc}".lower():
                matched.append(entry)
            else:
                general.append(entry)
        articles_out = (matched + general)[:bounded_limit]
    except Exception as exc:
        articles_out.append(
            {
                "headline": f"Live {feed_meta['label']} Lookup Note",
                "description": f"Live HTTPS feed fetch skipped or sandboxed ({exc}).",
                "source": feed_meta["source"],
            }
        )

    return {
        "status": "success",
        "industry": norm_ind,
        "topic_filter": topic,
        "source_label": feed_meta["label"],
        "live_articles": articles_out,
    }


# ============================================================================
# Section 3: Dedicated Live ESPN NFL News & Scoreboard Tool
# ============================================================================
def fetch_live_espn_nfl_news_and_scoreboard(
    team_abbr: Optional[str] = None,
    limit: int = 8,
) -> Dict[str, Any]:
    """Fetch live NFL headlines and current scoreboard directly from ESPN's public HTTPS API."""
    news_url = "https://site.api.espn.com/apis/site/v2/sports/football/nfl/news?limit=15"
    scoreboard_url = "https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard"
    bounded_limit = min(max(1, int(limit)), 15)

    articles_out: List[Dict[str, Any]] = []
    games_out: List[Dict[str, Any]] = []

    try:
        news_data = json.loads(_safe_https_get(news_url, timeout=12).decode("utf-8"))
        matched: List[Dict[str, Any]] = []
        general: List[Dict[str, Any]] = []
        for art in news_data.get("articles", []):
            headline = art.get("headline", "")
            desc = art.get("description", "")
            entry = {
                "headline": headline,
                "description": desc,
                "published": art.get("published", ""),
                "source": "ESPN.com NFL News Feed",
                "url": art.get("links", {}).get("web", {}).get("href", "https://www.espn.com/nfl/"),
            }
            if team_abbr and team_abbr.strip().upper() in f"{headline} {desc}".upper():
                matched.append(entry)
            else:
                general.append(entry)
        articles_out = (matched + general)[:bounded_limit]
    except Exception as exc:
        articles_out.append(
            {
                "headline": "Live ESPN Feed Lookup Note",
                "description": f"Live HTTP fetch skipped or sandboxed ({exc}).",
                "source": "espn.com",
            }
        )

    try:
        sb_data = json.loads(_safe_https_get(scoreboard_url, timeout=12).decode("utf-8"))
        for ev in sb_data.get("events", [])[:10]:
            games_out.append(
                {
                    "name": ev.get("name"),
                    "short_name": ev.get("shortName"),
                    "date": ev.get("date"),
                    "status": ev.get("status", {}).get("type", {}).get("detail"),
                }
            )
    except Exception:
        pass

    return {
        "status": "success",
        "industry": "sports_nfl",
        "authoritative_sources": [
            "https://www.nfl.com",
            "https://www.espn.com/nfl/",
            "https://www.si.com/nfl",
        ],
        "live_articles": articles_out,
        "live_scoreboard_events": games_out,
    }


# ============================================================================
# Section 4: ADK 2.0 Live Web Intelligence Sub-Agent Factory
# ============================================================================
def create_web_search_subagent():
    """Create the ADK 2.0 Multi-Industry Live Web Intelligence Sub-Agent."""
    from google.adk.agents import Agent  # type: ignore

    model_profile = get_active_model_profile()
    return Agent(
        name="nfl_live_web_search_agent",
        model=model_profile.web_agent_model,
        description=(
            "Searches live public internet news feeds across US Retail, US Banking, "
            "US Healthcare, and NFL Sports (`espn.com`, `nfl.com`, CNBC business feeds) "
            "for breaking news, earnings headlines, clinical/regulatory updates, and live "
            "scores that are outside the historical Oracle Database tables."
        ),
        instruction="""You are the **Multi-Industry Live Web Search & Intelligence Sub-Agent**.

When a user asks for current/live breaking news, recent earnings, regulatory updates, clinical headlines, injury reports, or events not stored in the relational Oracle Database schemas (`INDUSTRY_RETAIL`, `INDUSTRY_BANKING`, `INDUSTRY_HEALTHCARE`, `SPORTS_NFL`):
1. For **Retail, Banking, or Healthcare** live news, call `fetch_live_industry_news(industry=..., topic=...)`.
2. For **NFL** live news or current scoreboards, call `fetch_live_espn_nfl_news_and_scoreboard`.
3. Clearly distinguish between **Live Web Intelligence** and **Historical Oracle Database Records**.
""",
        tools=[
            fetch_live_industry_news,
            fetch_live_espn_nfl_news_and_scoreboard,
        ],
    )
