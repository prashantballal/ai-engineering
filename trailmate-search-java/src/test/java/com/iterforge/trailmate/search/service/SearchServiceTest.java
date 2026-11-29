package com.iterforge.trailmate.search.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.within;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.anyList;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import com.iterforge.trailmate.search.api.SearchResponse;
import com.iterforge.trailmate.search.api.TrailResult;
import com.iterforge.trailmate.search.data.ChunkRow;
import com.iterforge.trailmate.search.data.TrailChunkRepository;
import com.iterforge.trailmate.search.embedder.EmbedderClient;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

/**
 * The service with its collaborators replaced by Mockito mocks: no database, no embedder.
 * Python: test_search_without_rerank_dedupes_by_trail, test_rerank_can_change_the_order
 * (there the fakes are hand-written classes, FakeEmbedder and InMemoryRepository).
 */
@ExtendWith(MockitoExtension.class)
class SearchServiceTest {

	@Mock
	EmbedderClient embedder;

	@Mock
	TrailChunkRepository repository;

	/** A stand-in for the rows the database would return, nearest first (query vector = [1, 0, 0]). */
	private static final List<ChunkRow> ROWS = List.of(
			row("lake", "Overview", 1.0),
			row("lake", "Details", 0.99),
			row("falls", "Overview", 0.7071),
			row("summit", "Overview", 0.0));

	private SearchService service(boolean rerank) {
		when(embedder.embedQuery("q")).thenReturn(List.of(1.0f, 0.0f, 0.0f));
		when(repository.findNearest(anyString(), anyInt())).thenReturn(ROWS);
		return new SearchService(embedder, repository, new SearchProperties(rerank, 15));
	}

	@Test
	void withoutRerankKeepsTheBestChunkPerTrailRankedBySimilarity() {
		SearchResponse response = service(false).search("q", 3);

		assertThat(response.query()).isEqualTo("q");
		assertThat(response.results()).extracting(TrailResult::trailId)
				.containsExactly("lake", "falls", "summit");
		TrailResult top = response.results().get(0);
		assertThat(top.matchedSection()).isEqualTo("Overview");
		assertThat(top.score()).isEqualTo(top.similarity()); // no reranker: score = similarity
		assertThat(top.name()).isEqualTo("Lake");
		verify(embedder, never()).rerankScores(anyString(), anyList());
	}

	@Test
	void rerankCanChangeTheOrder() {
		SearchService service = service(true);
		// The cross-encoder loves "summit": 5.0 against 1.0 for "lake".
		when(embedder.rerankScores(eq("q"), anyList())).thenReturn(List.of(1.0, 1.0, 0.0, 5.0));

		SearchResponse response = service.search("q", 2);

		assertThat(response.results()).extracting(TrailResult::trailId)
				.containsExactly("summit", "lake");
		TrailResult top = response.results().get(0);
		assertThat(top.score()).isEqualTo(5.0); // the rerank score ranks...
		assertThat(top.similarity()).isCloseTo(0.0, within(1e-4)); // ...the cosine value is kept

		@SuppressWarnings("unchecked")
		ArgumentCaptor<List<String>> documents = ArgumentCaptor.forClass(List.class);
		verify(embedder).rerankScores(eq("q"), documents.capture());
		assertThat(documents.getValue().get(0)).startsWith("Lake — Overview:"); // the labelled text
	}

	@Test
	void fetchesFifteenCandidatesAndSendsTheVectorAsText() {
		service(false).search("q", 3);

		// 15 candidates, even though only 3 trails are wanted. The vector goes in pgvector's text form.
		verify(repository).findNearest("[1.0,0.0,0.0]", 15);
	}

	@Test
	void roundsScoresToFourPlaces() {
		assertThat(SearchService.round(0.123456, 4)).isEqualTo(0.1235);
		assertThat(SearchService.round(131.24, 1)).isEqualTo(131.2);
	}

	/** A database row. Implements the projection interface, the way Spring Data's proxy does. */
	private static ChunkRow row(String trailId, String section, double similarity) {
		String name = Character.toUpperCase(trailId.charAt(0)) + trailId.substring(1);
		return new ChunkRow() {
			public String getTrailId() { return trailId; }
			public String getSection() { return section; }
			public String getContent() { return trailId + " " + section; }
			public String getEmbeddedText() { return name + " — " + section + ": " + getContent(); }
			public Double getSimilarity() { return similarity; }
			public String getName() { return name; }
			public String getTagline() { return ""; }
			public String getDifficulty() { return "Easy"; }
			public Double getDistanceKm() { return 3.0; }
			public Double getElevationGainM() { return 10.0; }
			public String getBestFor() { return "x"; }
			public String getDogsAllowed() { return "Yes"; }
		};
	}
}
