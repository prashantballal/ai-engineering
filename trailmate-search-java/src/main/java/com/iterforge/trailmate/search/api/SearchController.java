package com.iterforge.trailmate.search.api;

import com.iterforge.trailmate.search.service.SearchService;
import jakarta.validation.Valid;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

/**
 * The HTTP API. Python: {@code api.py} (the two route functions inside {@code create_app}).
 *
 * <p>Spring creates one instance of this class and passes the {@link SearchService} bean to
 * its constructor ("constructor injection"). That replaces FastAPI's
 * {@code Depends(get_service)}: you declare what you need and the framework supplies it.
 */
@RestController
public class SearchController {

	private final SearchService service;

	public SearchController(SearchService service) {
		this.service = service;
	}

	/** {@code @Valid} runs the rules on {@link SearchRequest}; a failure becomes a 422 (see {@link ApiExceptionHandler}). */
	@PostMapping("/search")
	public SearchResponse search(@Valid @RequestBody SearchRequest body) {
		return service.search(body.query(), body.k());
	}

	@GetMapping("/health")
	public Health health() {
		return new Health("ok", "pgvector", service.countChunks());
	}

	/** {@code {"status":"ok","backend":"pgvector","chunks":<n>}}. This service only has the pgvector backend. */
	public record Health(String status, String backend, long chunks) {
	}
}
