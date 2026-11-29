package com.iterforge.trailmate.search.api;

/**
 * One trail in the search results. Python: {@code models.py: TrailResult}.
 *
 * <p>The JSON field names are snake_case ({@code trail_id}, {@code matched_section}, ...)
 * because {@code application.properties} sets
 * {@code spring.jackson.property-naming-strategy=SNAKE_CASE}. Jackson writes record
 * components in declaration order, so this order IS the JSON order of the contract.
 * The boxed {@code Double} fields may be {@code null} (written as JSON {@code null}),
 * like {@code float | None} in Python.
 */
public record TrailResult(
		String trailId,
		String name,
		String tagline,
		double score,          // the ranking score: the reranker's, or `similarity` if reranking is off
		double similarity,     // cosine similarity of the best-matching chunk: 1 = same meaning
		String matchedSection, // which section of the trail matched best
		String snippet,        // that section's text
		String difficulty,
		Double distanceKm,
		Double elevationGainM,
		String bestFor,
		String dogsAllowed) {
}
