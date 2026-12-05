// EXPECT: 1
// Spreading a sensitive object into the log fields.
export function track(logger: Logger, credentials: object): void {
  logger.info({ ...credentials, event: "track" });
}
