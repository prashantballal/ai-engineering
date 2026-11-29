package com.iterforge.trailmate.search.service;

import com.iterforge.trailmate.search.api.SearchResponse;
import com.iterforge.trailmate.search.api.TrailResult;
import com.iterforge.trailmate.search.data.TrailChunkRepository;
import com.iterforge.trailmate.search.embedder.EmbedderClient;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.List;
import java.util.stream.Collectors;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

/**
 * Search = embed the query, fetch the nearest chunks, rerank them, keep the best per trail.
 * Python: {@code service.py: SearchService}.
 *
 * <p>{@code @Service} makes this a bean. Spring calls the constructor with the Feign client,
 * the repository and the settings: the same three things Python's {@code create_app} passes
 * by hand.
 */
@Service
public class SearchService {

	private static final Logger log = LoggerFactory.getLogger(SearchService.class);

	private final EmbedderClient embedder;
	private final TrailChunkRepository repository;
	private final SearchProperties properties;

	public SearchService(EmbedderClient embedder, TrailChunkRepository repository,
			SearchProperties properties) {
		this.embedder = embedder;
		this.repository = repository;
		this.properties = properties;
	}

	public SearchResponse search(String query, int k) {
		long started = System.nanoTime();

		List<Float> vector = embedder.embedQuery(query);
		int limit = Math.max(properties.candidates(), k);
		List<ChunkHit> hits = repository.findNearest(toVectorLiteral(vector), limit).stream()
				.map(ChunkHit::from)
				.toList();

		if (properties.rerank() && !hits.isEmpty()) {
			List<String> documents = hits.stream().map(ChunkHit::embeddedText).toList();
			hits = Retrieval.rescored(hits, embedder.rerankScores(query, documents));
		}

		List<TrailResult> results = Retrieval.bestChunkPerTrail(hits, k).stream()
				.map(SearchService::toResult)
				.toList();
		double tookMs = round((System.nanoTime() - started) / 1_000_000.0, 1);

		// Metadata only. The query text is user input and never goes into the logs.
		log.info("search k={} candidates={} results={} took_ms={} top_trail={}", k, hits.size(),
				results.size(), tookMs, results.isEmpty() ? "-" : results.get(0).trailId());
		return new SearchResponse(query, results, tookMs);
	}

	/** Rows in {@code trail_chunks}, for {@code /health}. */
	public long countChunks() {
		return repository.count();
	}

	/** pgvector's text format: {@code [0.1,0.2,0.3]}. The SQL turns it into a vector with CAST. */
	static String toVectorLiteral(List<Float> vector) {
		return vector.stream().map(String::valueOf).collect(Collectors.joining(",", "[", "]"));
	}

	private static TrailResult toResult(ChunkHit hit) {
		ChunkHit.TrailFacts t = hit.trail();
		return new TrailResult(hit.trailId(), t.name(), t.tagline(),
				round(hit.score(), 4), round(hit.similarity(), 4), hit.section(), hit.content(),
				t.difficulty(), t.distanceKm(), t.elevationGainM(), t.bestFor(), t.dogsAllowed());
	}

	/** Python's {@code round(x, places)}, which rounds halves to even ("banker's rounding"). */
	static double round(double value, int places) {
		return BigDecimal.valueOf(value).setScale(places, RoundingMode.HALF_EVEN).doubleValue();
	}
}
