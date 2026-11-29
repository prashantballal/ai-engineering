package com.iterforge.trailmate.search.requestid;

import static org.assertj.core.api.Assertions.assertThat;

import feign.RequestTemplate;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.slf4j.MDC;
import org.springframework.mock.web.MockFilterChain;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;

/** The request-id filter and the Feign interceptor, with Spring's mock servlet objects. */
class RequestIdFilterTest {

	private final RequestIdFilter filter = new RequestIdFilter();

	@AfterEach
	void clearMdc() {
		MDC.clear();
	}

	/** Runs the filter. The "rest of the request" just records the MDC value it saw. */
	private String runFilter(MockHttpServletRequest request, MockHttpServletResponse response)
			throws Exception {
		AtomicReference<String> seenInMdc = new AtomicReference<>();
		MockFilterChain chain = new MockFilterChain() {
			@Override
			public void doFilter(jakarta.servlet.ServletRequest req, jakarta.servlet.ServletResponse res) {
				seenInMdc.set(MDC.get(RequestIdFilter.MDC_KEY));
			}
		};
		filter.doFilter(request, response, chain);
		return seenInMdc.get();
	}

	@Test
	void echoesTheCallersRequestId() throws Exception {
		MockHttpServletRequest request = new MockHttpServletRequest("GET", "/health");
		request.addHeader("X-Request-ID", "abc-123");
		MockHttpServletResponse response = new MockHttpServletResponse();

		String seen = runFilter(request, response);

		assertThat(response.getHeader("X-Request-ID")).isEqualTo("abc-123");
		assertThat(seen).isEqualTo("abc-123"); // in the MDC while the request runs...
		assertThat(MDC.get(RequestIdFilter.MDC_KEY)).isNull(); // ...and gone afterwards
	}

	@Test
	void generatesAnIdWhenThereIsNone() throws Exception {
		MockHttpServletResponse response = new MockHttpServletResponse();

		String seen = runFilter(new MockHttpServletRequest("GET", "/health"), response);

		assertThat(response.getHeader("X-Request-ID")).matches("[0-9a-f]{32}").isEqualTo(seen);
		assertThat(MDC.get(RequestIdFilter.MDC_KEY)).isNull();
	}

	@Test
	void replacesAnIdThatIsNotSafeToLog() throws Exception {
		MockHttpServletRequest request = new MockHttpServletRequest("GET", "/health");
		request.addHeader("X-Request-ID", "evil\nfake log line");
		MockHttpServletResponse response = new MockHttpServletResponse();

		runFilter(request, response);

		assertThat(response.getHeader("X-Request-ID")).matches("[0-9a-f]{32}");
	}

	@Test
	void feignForwardsTheIdToTheEmbedder() {
		MDC.put(RequestIdFilter.MDC_KEY, "abc-123");
		RequestTemplate template = new RequestTemplate();

		new RequestIdForwarder().apply(template);

		assertThat(template.headers().get("X-Request-ID")).containsExactly("abc-123");
	}

	@Test
	void feignSendsNoHeaderOutsideARequest() {
		RequestTemplate template = new RequestTemplate();

		new RequestIdForwarder().apply(template);

		assertThat(template.headers()).doesNotContainKey("X-Request-ID");
	}
}
