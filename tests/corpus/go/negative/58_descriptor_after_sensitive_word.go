package corpus

// EXPECT: 0
// A describing word right after the sensitive one: the type, the expiry, the file of a credential.
import "log/slog"

type row struct{ IdentityCredentialTypeID *int }

const CredentialTypeCodeAuth = "code"

func audit(logger *slog.Logger, r row, tokenExpiryHours int, credentialsFile string) {
	logger.Info("factor added", "type", CredentialTypeCodeAuth)
	logger.Warn("unknown credential type id", "id", *r.IdentityCredentialTypeID)
	logger.Info("config", "ttl_hours", tokenExpiryHours, "file", credentialsFile)
}
