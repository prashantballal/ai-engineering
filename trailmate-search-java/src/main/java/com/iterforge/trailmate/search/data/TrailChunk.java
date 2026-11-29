package com.iterforge.trailmate.search.data;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

/**
 * One row of the {@code trail_chunks} table (see {@code infra/postgres/init/001_schema.sql}).
 *
 * <p>A JPA {@code @Entity} maps a class to a table. The table belongs to the SQL script, not
 * to this class: Hibernate never creates or alters it ({@code ddl-auto=none}).
 *
 * <p>The {@code embedding vector(384)} column is deliberately not mapped. JPA has no
 * {@code vector} type, and the only query that needs it is the native one in
 * {@link TrailChunkRepository}. This service only reads, so the class has getters and no setters.
 * JPA needs a no-argument constructor, which Java provides when we write no constructor.
 */
@Entity
@Table(name = "trail_chunks")
public class TrailChunk {

	@Id
	private Long id;

	@Column(name = "trail_id")
	private String trailId;

	private String section;

	private int position;

	private String content;

	@Column(name = "embedded_text")
	private String embeddedText;

	public Long getId() {
		return id;
	}

	public String getTrailId() {
		return trailId;
	}

	public String getSection() {
		return section;
	}

	public int getPosition() {
		return position;
	}

	public String getContent() {
		return content;
	}

	public String getEmbeddedText() {
		return embeddedText;
	}
}
