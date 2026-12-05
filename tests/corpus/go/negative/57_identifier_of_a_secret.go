package corpus

// EXPECT: 0
// Shapes from a merchant API-key service and an IAM service: the ID of a key or credential is an
// identifier, not the secret. The API key itself is not logged.
import "log/slog"

type credential struct{ ID string }

func introspect(logger *slog.Logger, credentialID uint, apiKeyID string, creds credential) {
	logger.Info("api key introspected", "credential_id", credentialID)
	logger.Warn("revoke: api key not found", "id", apiKeyID)
	logger.Warn("guest credentials", "credentialID", creds.ID)
}
