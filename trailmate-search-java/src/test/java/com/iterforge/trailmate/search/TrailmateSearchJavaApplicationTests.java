package com.iterforge.trailmate.search;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.iterforge.trailmate.search.data.ChunkRow;
import com.iterforge.trailmate.search.data.TrailChunkRepository;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.http.MediaType;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

/**
 * The whole application wired together, minus the database. This replaces the generated
 * "contextLoads" test, which needed a running Postgres.
 *
 * <ul>
 *   <li>The database auto-configuration is switched off and the repository is a Mockito mock.</li>
 *   <li>The embedder is a tiny stub HTTP server on 127.0.0.1 (a random free port, no outside
 *       network), so the real Feign client sends real HTTP. That checks the JSON names on the
 *       wire ({@code input_type}) and that {@code X-Request-ID} is passed on.</li>
 * </ul>
 */
@SpringBootTest(properties = "spring.autoconfigure.exclude="
		+ "org.springframework.boot.jdbc.autoconfigure.DataSourceAutoConfiguration,"
		+ "org.springframework.boot.hibernate.autoconfigure.HibernateJpaAutoConfiguration,"
		+ "org.springframework.boot.data.jpa.autoconfigure.DataJpaRepositoriesAutoConfiguration")
@AutoConfigureMockMvc
class TrailmateSearchJavaApplicationTests {

	/** What the stub embedder received: path -> body, path -> X-Request-ID header. */
	static final Map<String, String> bodies = new ConcurrentHashMap<>();
	static final Map<String, String> requestIds = new ConcurrentHashMap<>();
	static final HttpServer embedder = startStubEmbedder();

	@DynamicPropertySource
	static void embedderUrl(DynamicPropertyRegistry registry) {
		registry.add("trailmate.embedder-url",
				() -> "http://127.0.0.1:" + embedder.getAddress().getPort());
	}

	@AfterAll
	static void stopStubEmbedder() {
		embedder.stop(0);
	}

	@Autowired
	MockMvc mvc;

	@MockitoBean
	TrailChunkRepository repository;

	@Test
	void searchGoesThroughFeignToTheEmbedder() throws Exception {
		ChunkRow row = org.mockito.Mockito.mock(ChunkRow.class);
		when(row.getTrailId()).thenReturn("old-mill-loop");
		when(row.getSection()).thenReturn("Overview");
		when(row.getEmbeddedText()).thenReturn("Old Mill Loop — Overview: ...");
		when(row.getSimilarity()).thenReturn(0.4792);
		when(repository.findNearest(anyString(), anyInt())).thenReturn(List.of(row));

		mvc.perform(post("/search").header("X-Request-ID", "test-id-1")
						.contentType(MediaType.APPLICATION_JSON)
						.content("{\"query\": \"easy walk past old ruins\"}"))
				.andExpect(status().isOk())
				.andExpect(jsonPath("$.results[0].trail_id").value("old-mill-loop"))
				.andExpect(jsonPath("$.results[0].score").value(8.2173))     // from /rerank
				.andExpect(jsonPath("$.results[0].similarity").value(0.4792)); // from the database

		assertThat(bodies.get("/embed"))
				.isEqualTo("{\"texts\":[\"easy walk past old ruins\"],\"input_type\":\"query\"}");
		assertThat(bodies.get("/rerank")).isEqualTo(
				"{\"query\":\"easy walk past old ruins\",\"documents\":[\"Old Mill Loop — Overview: ...\"]}");
		assertThat(requestIds).containsEntry("/embed", "test-id-1").containsEntry("/rerank", "test-id-1");
	}

	/** Answers /embed with a fixed vector and /rerank with a fixed score. */
	private static HttpServer startStubEmbedder() {
		try {
			HttpServer server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
			server.createContext("/", exchange -> {
				String path = exchange.getRequestURI().getPath();
				bodies.put(path, new String(exchange.getRequestBody().readAllBytes(), StandardCharsets.UTF_8));
				String id = exchange.getRequestHeaders().getFirst("X-Request-ID");
				if (id != null) {
					requestIds.put(path, id);
				}
				String answer = path.equals("/embed")
						? "{\"model\":\"m\",\"dimensions\":3,\"embeddings\":[[0.1,0.2,0.3]]}"
						: "{\"model\":\"r\",\"scores\":[8.21734]}";
				byte[] bytes = answer.getBytes(StandardCharsets.UTF_8);
				exchange.getResponseHeaders().add("Content-Type", "application/json");
				exchange.sendResponseHeaders(200, bytes.length);
				exchange.getResponseBody().write(bytes);
				exchange.close();
			});
			server.start();
			return server;
		}
		catch (IOException e) {
			throw new IllegalStateException(e);
		}
	}
}
