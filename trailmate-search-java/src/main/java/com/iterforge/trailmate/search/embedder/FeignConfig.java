package com.iterforge.trailmate.search.embedder;

import org.springframework.cloud.openfeign.EnableFeignClients;
import org.springframework.context.annotation.Configuration;

/**
 * Switches Feign on: finds the {@code @FeignClient} interfaces in this package and
 * creates their implementations as beans.
 *
 * <p>Why not put {@code @EnableFeignClients} on the application class? Test "slices" such as
 * {@code @WebMvcTest} reuse the application class but leave out Feign's auto-configuration,
 * so the annotation there would make those tests fail. A separate {@code @Configuration}
 * class is skipped by the slices.
 */
@Configuration
@EnableFeignClients(basePackageClasses = EmbedderClient.class)
public class FeignConfig {
}
