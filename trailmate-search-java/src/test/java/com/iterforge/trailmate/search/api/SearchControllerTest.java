package com.iterforge.trailmate.search.api;

import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.iterforge.trailmate.search.service.SearchService;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.webmvc.test.autoconfigure.WebMvcTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

/**
 * The HTTP contract. {@code @WebMvcTest} is a "slice": it starts only the web layer (this
 * controller, the exception handler, filters, Jackson) and no database, Feign or service.
 * {@code @MockitoBean} puts a mock SearchService in its place. MockMvc sends fake requests
 * without opening a port. Python: test_search_endpoint_contract, test_bad_requests_are_rejected,
 * test_health_reports_the_index.
 */
@WebMvcTest(SearchController.class)
class SearchControllerTest {

	@Autowired
	MockMvc mvc;

	@MockitoBean
	SearchService service;

	@Test
	void searchReturnsTheExactContract() throws Exception {
		TrailResult result = new TrailResult("old-mill-loop", "Old Mill Loop", "Ruins and a creek",
				8.2173, 0.4792, "Overview", "A flat loop past the old mill.", "Easy", 2.5, 20.0,
				"History buffs", "Yes, on leash");
		when(service.search("easy walk past old ruins", 1))
				.thenReturn(new SearchResponse("easy walk past old ruins", List.of(result), 131.2));

		// Compared as a string, so the field names AND their order are both checked.
		String expected = """
				{"query":"easy walk past old ruins",\
				"results":[{"trail_id":"old-mill-loop","name":"Old Mill Loop","tagline":"Ruins and a creek",\
				"score":8.2173,"similarity":0.4792,"matched_section":"Overview",\
				"snippet":"A flat loop past the old mill.","difficulty":"Easy","distance_km":2.5,\
				"elevation_gain_m":20.0,"best_for":"History buffs","dogs_allowed":"Yes, on leash"}],\
				"took_ms":131.2}""";

		mvc.perform(post("/search").contentType(MediaType.APPLICATION_JSON)
						.content("{\"query\": \"easy walk past old ruins\", \"k\": 1}"))
				.andExpect(status().isOk())
				.andExpect(content().string(expected));
	}

	@Test
	void missingFactsAreWrittenAsNull() throws Exception {
		TrailResult result = new TrailResult("t", "T", "", 1.0, 1.0, "Overview", "", null, null,
				null, null, null);
		when(service.search("x", 3)).thenReturn(new SearchResponse("x", List.of(result), 1.0));

		mvc.perform(post("/search").contentType(MediaType.APPLICATION_JSON).content("{\"query\":\"x\"}"))
				.andExpect(status().isOk())
				.andExpect(content().json("""
						{"results":[{"difficulty":null,"distance_km":null,"dogs_allowed":null}]}"""));
	}

	@Test
	void kDefaultsToThree() throws Exception {
		when(service.search("x", 3)).thenReturn(new SearchResponse("x", List.of(), 1.0));

		mvc.perform(post("/search").contentType(MediaType.APPLICATION_JSON).content("{\"query\":\"x\"}"))
				.andExpect(status().isOk());

		verify(service).search("x", 3);
	}

	@ParameterizedTest
	@ValueSource(strings = {
			"{}",                           // no query
			"{\"query\": \"\"}",            // empty query
			"{\"query\": \"x\", \"k\": 0}", // k below 1
			"{\"query\": \"x\", \"k\": 11}", // k above 10
			"{\"query\": \"x\", \"k\": \"three\"}", // wrong type
			"not json"})
	void badRequestsAreRejectedWith422(String body) throws Exception {
		mvc.perform(post("/search").contentType(MediaType.APPLICATION_JSON).content(body))
				.andExpect(status().isUnprocessableContent());

		verify(service, never()).search(anyString(), anyInt());
	}

	@Test
	void aQueryOver500CharactersIsRejected() throws Exception {
		String body = "{\"query\": \"" + "a".repeat(501) + "\"}";

		mvc.perform(post("/search").contentType(MediaType.APPLICATION_JSON).content(body))
				.andExpect(status().isUnprocessableContent());
	}

	@Test
	void healthReportsTheChunkCount() throws Exception {
		when(service.countChunks()).thenReturn(4L);

		mvc.perform(get("/health"))
				.andExpect(status().isOk())
				.andExpect(content().string("{\"status\":\"ok\",\"backend\":\"pgvector\",\"chunks\":4}"));
	}

	@Test
	void theRequestIdFilterIsPartOfTheWebLayer() throws Exception {
		when(service.countChunks()).thenReturn(4L);

		mvc.perform(get("/health").header("X-Request-ID", "abc-123"))
				.andExpect(header().string("X-Request-ID", "abc-123"));
	}
}
