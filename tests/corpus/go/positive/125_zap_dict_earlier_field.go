package corpus

// EXPECT: 1
// Third external review: the first field contains the password.

import "go.uber.org/zap"

func audit(logger *zap.Logger, password string) {
    logger.Info("event", zap.Dict("group",
        zap.String("value", password),
        zap.String("state", "ok"),
    ))
}
