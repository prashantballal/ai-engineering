package com.iterforge.trailmate.search.data;

import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

/**
 * Database access. Python: {@code repository.py: PgvectorRepository}.
 *
 * <p>Spring Data writes the implementation of this interface at startup. From
 * {@link JpaRepository} we inherit ready-made methods such as {@code count()}
 * ({@code SELECT count(*) FROM trail_chunks}, used by {@code /health}).
 */
public interface TrailChunkRepository extends JpaRepository<TrailChunk, Long> {

	/**
	 * The {@code limit} chunks closest to the query vector. This mirrors {@code NEAREST_SQL}.
	 *
	 * <p>Why native SQL and not JPQL (JPA's own query language)? JPQL only knows standard SQL
	 * operators and types. It has never heard of pgvector's {@code <=>} (cosine distance) or
	 * the {@code vector} type, so this query has to be written in PostgreSQL's own dialect.
	 * {@code nativeQuery = true} sends it to the database unchanged.
	 *
	 * <p>How the vector gets in: JDBC has no {@code vector} type either, so the service passes
	 * the vector as text in pgvector's format, {@code '[0.1,0.2,...]'}, and
	 * {@code CAST(:query AS vector)} turns it into a vector inside Postgres. (Python registers
	 * a pgvector adapter with psycopg instead.)
	 *
	 * <p>{@code <=>} is cosine distance, so {@code similarity = 1 - distance}, and
	 * {@code ORDER BY} the distance lets the HNSW index find the nearest rows fast. The aliases
	 * are double-quoted because Postgres folds unquoted names to lower case, and the projection
	 * getters need {@code trailId}, not {@code trailid}. The {@code REAL} columns are cast to
	 * {@code double precision} to match the {@code Double} getters.
	 */
	@Query(value = """
			SELECT c.trail_id      AS "trailId",
			       c.section       AS "section",
			       c.content       AS "content",
			       c.embedded_text AS "embeddedText",
			       1 - (c.embedding <=> CAST(:query AS vector)) AS "similarity",
			       t.name          AS "name",
			       t.tagline       AS "tagline",
			       t.difficulty    AS "difficulty",
			       CAST(t.distance_km AS double precision)      AS "distanceKm",
			       CAST(t.elevation_gain_m AS double precision) AS "elevationGainM",
			       t.best_for      AS "bestFor",
			       t.dogs_allowed  AS "dogsAllowed"
			FROM trail_chunks AS c
			JOIN trails AS t ON t.trail_id = c.trail_id
			ORDER BY c.embedding <=> CAST(:query AS vector)
			LIMIT :limit
			""", nativeQuery = true)
	List<ChunkRow> findNearest(@Param("query") String query, @Param("limit") int limit);
}
