import type { Config } from "../src/config.js";

export const TEST_KEY = "test-internal-key-0123456789-abcdefghijk";

export function testConfig(): Config {
  return { port: 0, host: "127.0.0.1", dbPath: ":memory:", internalApiKey: TEST_KEY };
}
