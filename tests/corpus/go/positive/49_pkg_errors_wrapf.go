package corpus

// EXPECT: 1
// github.com/pkg/errors formats the message like fmt.Errorf; the wrapped error is logged later.
import "github.com/pkg/errors"

func refresh(err error, token string) error {
	return errors.Wrapf(err, "refresh failed for %s", token)
}
