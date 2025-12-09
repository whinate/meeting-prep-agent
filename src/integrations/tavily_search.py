"""Tavily Search API integration for research."""

import asyncio
from typing import Protocol

from tavily import TavilyClient

from src.models import CompanyResearch, PersonResearch


class ResearchProvider(Protocol):
    """Protocol for research providers (enables future extensions like Proxycurl)."""

    async def research_person(
        self,
        email: str,
        name: str | None = None,
        company: str | None = None,
    ) -> PersonResearch: ...

    async def research_company(
        self,
        domain: str,
        name: str | None = None,
    ) -> CompanyResearch: ...


class TavilyResearcher:
    """Research people and companies using Tavily search API."""

    def __init__(self, api_key: str):
        self.client = TavilyClient(api_key=api_key)

    def _sync_search(
        self,
        query: str,
        search_depth: str = "advanced",
        max_results: int = 5,
    ) -> dict:
        """Perform a synchronous Tavily search."""
        return self.client.search(
            query=query,
            search_depth=search_depth,
            max_results=max_results,
            include_answer=True,
            include_raw_content=False,
        )

    async def _search(
        self,
        query: str,
        search_depth: str = "advanced",
        max_results: int = 5,
    ) -> dict:
        """Perform an async Tavily search."""
        # Tavily client is sync, so we run in executor
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None,
            lambda: self._sync_search(query, search_depth, max_results),
        )

    async def research_person(
        self,
        email: str,
        name: str | None = None,
        company: str | None = None,
    ) -> PersonResearch:
        """
        Research a person using web search.

        Constructs intelligent search queries to find:
        - Professional background
        - Current role and company
        - Recent activity/news
        - LinkedIn profile info (from search results, not direct scraping)
        """
        # Build search queries
        queries = []

        if name and company:
            queries.append(f'"{name}" "{company}"')
            queries.append(f'"{name}" {company} LinkedIn')
        elif name:
            domain = email.split("@")[1]
            queries.append(f'"{name}" {domain}')
            queries.append(f'"{name}" LinkedIn')
        else:
            # Fall back to email domain search
            domain = email.split("@")[1]
            company_name = domain.split(".")[0].title()
            queries.append(f"{company_name} team leadership")

        # Run primary search
        primary_query = queries[0]
        results = await self._search(primary_query, max_results=5)

        # Extract information from results
        sources = []
        recent_activity = []

        for result in results.get("results", []):
            sources.append(result.get("url", ""))
            # Extract snippets as recent activity
            content = result.get("content", "")
            if content and len(content) > 50:
                recent_activity.append(content[:200] + "..." if len(content) > 200 else content)

        # Use Tavily's AI-generated answer as bio
        bio = results.get("answer", "")

        # Try to extract title from results
        title = None
        for result in results.get("results", []):
            content = result.get("content", "").lower()
            # Look for common title patterns
            for pattern in ["ceo", "cto", "cfo", "founder", "director", "manager", "vp ", "vice president"]:
                if pattern in content:
                    # Extract surrounding context
                    idx = content.find(pattern)
                    title_snippet = result.get("content", "")[max(0, idx-20):idx+50]
                    title = title_snippet.strip()
                    break
            if title:
                break

        return PersonResearch(
            email=email,
            name=name,
            title=title,
            company=company,
            bio=bio if bio else None,
            recent_activity=recent_activity[:3],  # Limit to 3
            sources=sources[:5],
            raw_search_results=str(results),
        )

    async def research_company(
        self,
        domain: str,
        name: str | None = None,
    ) -> CompanyResearch:
        """
        Research a company using web search.

        Looks for:
        - Company description and what they do
        - Recent news and announcements
        - Industry and company size
        - Key facts (funding, products, etc.)
        """
        company_name = name or domain.split(".")[0].title()

        # Search for company overview
        overview_query = f'"{company_name}" company about'
        overview_results = await self._search(overview_query, max_results=3)

        # Search for recent news
        news_query = f'"{company_name}" news 2024 2025'
        news_results = await self._search(news_query, max_results=5)

        # Combine sources
        sources = []
        for result in overview_results.get("results", []) + news_results.get("results", []):
            url = result.get("url", "")
            if url and url not in sources:
                sources.append(url)

        # Extract recent news
        recent_news = []
        for result in news_results.get("results", []):
            title = result.get("title", "")
            if title:
                recent_news.append(title)

        # Use AI answer for description
        description = overview_results.get("answer", "")

        # Try to extract key facts
        key_facts = []
        for result in overview_results.get("results", []):
            content = result.get("content", "")
            # Look for funding/size indicators
            if any(word in content.lower() for word in ["raised", "funding", "employees", "founded"]):
                key_facts.append(content[:150] + "..." if len(content) > 150 else content)

        # Try to identify industry
        industry = None
        combined_content = " ".join(
            r.get("content", "") for r in overview_results.get("results", [])
        ).lower()
        industry_keywords = {
            "saas": "SaaS",
            "fintech": "Fintech",
            "healthcare": "Healthcare",
            "e-commerce": "E-commerce",
            "artificial intelligence": "AI/ML",
            "machine learning": "AI/ML",
            "cybersecurity": "Cybersecurity",
            "enterprise": "Enterprise Software",
            "consumer": "Consumer",
            "marketplace": "Marketplace",
        }
        for keyword, label in industry_keywords.items():
            if keyword in combined_content:
                industry = label
                break

        return CompanyResearch(
            domain=domain,
            name=company_name,
            description=description if description else None,
            industry=industry,
            recent_news=recent_news[:5],
            key_facts=key_facts[:3],
            sources=sources[:5],
            raw_search_results=str(overview_results) + str(news_results),
        )

    async def research_batch(
        self,
        people: list[tuple[str, str | None, str | None]],  # (email, name, company)
        companies: list[tuple[str, str | None]],  # (domain, name)
        max_concurrent: int = 3,
    ) -> tuple[list[PersonResearch], list[CompanyResearch]]:
        """
        Research multiple people and companies with concurrency control.

        Args:
            people: List of (email, name, company) tuples
            companies: List of (domain, name) tuples
            max_concurrent: Maximum concurrent requests
        """
        semaphore = asyncio.Semaphore(max_concurrent)

        async def research_person_limited(email: str, name: str | None, company: str | None):
            async with semaphore:
                return await self.research_person(email, name, company)

        async def research_company_limited(domain: str, name: str | None):
            async with semaphore:
                return await self.research_company(domain, name)

        # Create tasks
        person_tasks = [
            research_person_limited(email, name, company)
            for email, name, company in people
        ]
        company_tasks = [
            research_company_limited(domain, name)
            for domain, name in companies
        ]

        # Run all tasks
        all_results = await asyncio.gather(
            *person_tasks,
            *company_tasks,
            return_exceptions=True,
        )

        # Split results
        person_results = []
        for i, result in enumerate(all_results[:len(people)]):
            if isinstance(result, Exception):
                # Create empty result on error
                email, name, company = people[i]
                person_results.append(
                    PersonResearch(email=email, name=name, company=company)
                )
            else:
                person_results.append(result)

        company_results = []
        for i, result in enumerate(all_results[len(people):]):
            if isinstance(result, Exception):
                domain, name = companies[i]
                company_results.append(
                    CompanyResearch(domain=domain, name=name)
                )
            else:
                company_results.append(result)

        return person_results, company_results
