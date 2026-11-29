package com.iterforge.trailmate.search.embedder;

import java.util.List;
import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;

/**
 * Calls trailmate-embedder. Python: {@code embedder_client.py: EmbedderClient}.
 *
 * <p>This is a "declarative" HTTP client: you write only the interface, and OpenFeign
 * generates the class that does the HTTP calls at startup. Each abstract method is one
 * endpoint, described with the same annotations a controller uses. The base URL comes from
 * the {@code trailmate.embedder-url} setting ({@code EMBEDDER_URL}). The JSON field names are
 * snake_case thanks to the global Jackson setting, so {@code inputType} goes over the wire as
 * {@code input_type}.
 *
 * <p>A non-2xx answer throws a {@code feign.FeignException}, much like httpx's
 * {@code raise_for_status()}. Nothing catches it, so the search request fails with HTTP 500,
 * the same as in Python.
 */
@FeignClient(name = "embedder", url = "${trailmate.embedder-url}")
public interface EmbedderClient {

	/** {@code POST /embed}: texts in, one vector per text out. */
	@PostMapping("/embed")
	EmbedResponse embed(@RequestBody EmbedRequest request);

	/** {@code POST /rerank}: one score per document, in the same order as the documents. */
	@PostMapping("/rerank")
	RerankResponse rerank(@RequestBody RerankRequest request);

	/**
	 * The query vector. Python: {@code embed_query}. A {@code default} method has a body, so
	 * Feign does not turn it into an HTTP call: it is a convenience built on {@link #embed}.
	 * {@code input_type "query"} lets the embedder add a query prefix for models that need one.
	 */
	default List<Float> embedQuery(String text) {
		return embed(new EmbedRequest(List.of(text), "query")).embeddings().get(0);
	}

	/** The cross-encoder scores. Python: {@code rerank}. */
	default List<Double> rerankScores(String query, List<String> documents) {
		return rerank(new RerankRequest(query, documents)).scores();
	}

	// The JSON bodies, as records. They mirror the pydantic models in trailmate-embedder's api.py.

	record EmbedRequest(List<String> texts, String inputType) {
	}

	record EmbedResponse(String model, int dimensions, List<List<Float>> embeddings) {
	}

	record RerankRequest(String query, List<String> documents) {
	}

	record RerankResponse(String model, List<Double> scores) {
	}
}
