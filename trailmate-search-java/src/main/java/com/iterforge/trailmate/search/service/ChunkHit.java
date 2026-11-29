package com.iterforge.trailmate.search.service;

import com.iterforge.trailmate.search.data.ChunkRow;

/**
 * One matching chunk and its trail. Python: {@code retrieval.py: ChunkHit}.
 *
 * @param embeddedText the labelled text that was embedded: what the reranker reads
 * @param score        the ranking score (the rerank score once reranked)
 * @param similarity   cosine similarity from the vector search
 * @param trail        the trail's facts (Python keeps these in a dict)
 */
public record ChunkHit(String trailId, String section, String content, String embeddedText,
		double score, double similarity, TrailFacts trail) {

	/** The trail's columns from the {@code trails} table. Any of them may be {@code null}. */
	public record TrailFacts(String name, String tagline, String difficulty, Double distanceKm,
			Double elevationGainM, String bestFor, String dogsAllowed) {
	}

	/** A database row as a hit. Before reranking, the score is the similarity. */
	public static ChunkHit from(ChunkRow row) {
		double similarity = row.getSimilarity();
		TrailFacts trail = new TrailFacts(row.getName(), row.getTagline(), row.getDifficulty(),
				row.getDistanceKm(), row.getElevationGainM(), row.getBestFor(), row.getDogsAllowed());
		return new ChunkHit(row.getTrailId(), row.getSection(), row.getContent(),
				row.getEmbeddedText(), similarity, similarity, trail);
	}

	/** A copy with a new ranking score. Records are immutable. Python: {@code dataclasses.replace}. */
	public ChunkHit withScore(double newScore) {
		return new ChunkHit(trailId, section, content, embeddedText, newScore, similarity, trail);
	}
}
