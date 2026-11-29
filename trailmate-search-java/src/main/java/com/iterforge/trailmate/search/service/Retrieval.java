package com.iterforge.trailmate.search.service;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * The retrieval policy: many chunks in, a few distinct trails out. Python: {@code retrieval.py}.
 *
 * <p>Two stages. Vector search is fast but compares whole-text summaries. A cross-encoder
 * reads the query and a chunk together, so it ranks better, but it is too slow to run over
 * everything. So vectors pick ~15 candidate chunks, the cross-encoder re-orders them, and
 * then we keep one chunk per trail, so three chunks of one trail can't hide the alternatives.
 *
 * <p>Pure functions with no Spring in them, so they are easy to unit test.
 */
public final class Retrieval {

	private Retrieval() {
		// only static methods, so no instances
	}

	/** The same hits, with the reranker's scores as their ranking scores. */
	public static List<ChunkHit> rescored(List<ChunkHit> hits, List<Double> scores) {
		if (hits.size() != scores.size()) { // Python: zip(..., strict=True)
			throw new IllegalStateException(
					"reranker returned " + scores.size() + " scores for " + hits.size() + " hits");
		}
		List<ChunkHit> result = new ArrayList<>();
		for (int i = 0; i < hits.size(); i++) {
			result.add(hits.get(i).withScore(scores.get(i)));
		}
		return result;
	}

	/** The highest-scoring chunk of each trail, best first, at most {@code k} of them. */
	public static List<ChunkHit> bestChunkPerTrail(List<ChunkHit> hits, int k) {
		List<ChunkHit> byScore = new ArrayList<>(hits);
		byScore.sort(Comparator.comparingDouble(ChunkHit::score).reversed());
		// LinkedHashMap keeps insertion order, like a Python dict.
		Map<String, ChunkHit> best = new LinkedHashMap<>();
		for (ChunkHit hit : byScore) {
			best.putIfAbsent(hit.trailId(), hit); // the first one seen is the highest-scoring
		}
		return best.values().stream().limit(k).toList();
	}
}
