package corpus

// EXPECT: 0
// Keys that name a derived or already transformed value: the domain of an address, the last four
// digits, a masked or hashed copy. The dictionary word inside them describes what was removed.
import "go.uber.org/zap"

func audit(logger *zap.Logger, domain, last4, masked, hashed string) {
	logger.Info("audit",
		zap.String("email_domain", domain),
		zap.String("pan_last4", last4),
		zap.String("masked_pan", masked),
		zap.String("hashedPassword", hashed),
	)
}
