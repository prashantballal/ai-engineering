package com.iterforge.trailmate.search.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.List;
import org.junit.jupiter.api.Test;

/** Plain unit tests: no Spring, no mocks. Python: test_keeps_only_the_best_chunk_of_each_trail, ... */
class RetrievalTest {

	private static final ChunkHit.TrailFacts FACTS =
			new ChunkHit.TrailFacts("", "", "Easy", 3.0, 10.0, "x", "Yes");

	private static ChunkHit hit(String trailId, String section, double score) {
		return new ChunkHit(trailId, section, "", "", score, score, FACTS);
	}

	@Test
	void keepsOnlyTheBestChunkOfEachTrail() {
		List<ChunkHit> hits = List.of(hit("a", "Overview", 0.9), hit("a", "Details", 0.8),
				hit("b", "Notes", 0.85));

		List<ChunkHit> best = Retrieval.bestChunkPerTrail(hits, 3);

		assertThat(best).extracting(ChunkHit::trailId, ChunkHit::section)
				.containsExactly(
						org.assertj.core.groups.Tuple.tuple("a", "Overview"),
						org.assertj.core.groups.Tuple.tuple("b", "Notes"));
	}

	@Test
	void returnsAtMostKTrailsInScoreOrder() {
		List<ChunkHit> hits = List.of(hit("a", "Overview", 0.2), hit("b", "Overview", 0.9),
				hit("c", "Overview", 0.5), hit("d", "Overview", 0.7));

		assertThat(Retrieval.bestChunkPerTrail(hits, 2)).extracting(ChunkHit::trailId)
				.containsExactly("b", "d");
	}

	@Test
	void rescoredReplacesTheScoreAndKeepsTheSimilarity() {
		List<ChunkHit> rescored = Retrieval.rescored(List.of(hit("a", "Overview", 0.9)), List.of(5.0));

		assertThat(rescored.get(0).score()).isEqualTo(5.0);
		assertThat(rescored.get(0).similarity()).isEqualTo(0.9);
	}

	@Test
	void rescoredRejectsAScoreCountMismatch() {
		assertThatThrownBy(() -> Retrieval.rescored(List.of(hit("a", "Overview", 0.9)), List.of()))
				.isInstanceOf(IllegalStateException.class);
	}
}
