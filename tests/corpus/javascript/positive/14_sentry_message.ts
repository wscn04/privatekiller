// EXPECT: 1
// Sentry sends the message to a third party.
import * as Sentry from "@sentry/react";

export function reportLogin(email: string): void {
  Sentry.captureMessage(`login failed for ${email}`);
}
