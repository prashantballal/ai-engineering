package com.iterforge.trailmate.search;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;

/**
 * Entry point. Python equivalent: {@code __init__.py: main()} plus {@code api.py: create_app()}.
 *
 * <p>{@code @SpringBootApplication} turns on component scanning: every class in this package
 * (and below) annotated with {@code @Component}, {@code @Service}, {@code @RestController}, ...
 * becomes a "bean" that Spring creates once and injects wherever it is needed.
 * {@code @ConfigurationPropertiesScan} does the same for {@code @ConfigurationProperties}
 * records such as {@link com.iterforge.trailmate.search.service.SearchProperties}.
 */
@SpringBootApplication
@ConfigurationPropertiesScan
public class TrailmateSearchJavaApplication {

	public static void main(String[] args) {
		SpringApplication.run(TrailmateSearchJavaApplication.class, args);
	}

}
