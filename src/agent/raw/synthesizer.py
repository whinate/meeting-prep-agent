"""Node 3: Synthesize the final dossier."""

from datetime import datetime

from src.integrations.anthropic_llm import AnthropicLLM
from src.models import Dossier, ExtractedInfo, Meeting, ResearchResults


async def synthesize_dossier(
    meeting: Meeting,
    extracted: ExtractedInfo,
    research: ResearchResults,
    llm: AnthropicLLM,
) -> Dossier:
    """
    Generate the final meeting prep dossier.

    This is Node 3 of the pipeline:
    - Combine all research into a coherent dossier
    - Generate tailored talking points
    - Identify risks and opportunities

    Args:
        meeting: The original meeting
        extracted: Extracted meeting info (type, topics)
        research: Research results for people and companies
        llm: Anthropic LLM client for synthesis

    Returns:
        Complete Dossier ready for email
    """
    # Generate talking points and risks/opportunities
    talking_points, risks_opps = await llm.synthesize_dossier(
        meeting=meeting,
        people=research.people,
        companies=research.companies,
        meeting_type=extracted.meeting_type,
        topics=extracted.topics,
    )

    return Dossier(
        meeting=meeting,
        meeting_type=extracted.meeting_type,
        meeting_context=extracted.context,
        people=research.people,
        companies=research.companies,
        talking_points=talking_points,
        risks_and_opportunities=risks_opps,
        generated_at=datetime.utcnow(),
    )
