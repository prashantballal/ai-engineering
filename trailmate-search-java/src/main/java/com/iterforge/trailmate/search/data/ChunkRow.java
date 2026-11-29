package com.iterforge.trailmate.search.data;

/**
 * One row of the nearest-chunks query: a chunk plus its trail's facts.
 *
 * <p>This is an "interface projection". We write only the getters, and Spring Data
 * creates an object for each result row, matching each getter to the column with the same
 * name ({@code getTrailId()} reads the column aliased {@code "trailId"}). Python builds a
 * {@code ChunkHit} straight from the row tuple; here the projection is that row.
 */
public interface ChunkRow {

	String getTrailId();

	String getSection();

	String getContent();

	String getEmbeddedText();

	Double getSimilarity();

	String getName();

	String getTagline();

	String getDifficulty();

	Double getDistanceKm();

	Double getElevationGainM();

	String getBestFor();

	String getDogsAllowed();
}
