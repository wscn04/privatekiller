package corpus

// EXPECT: 0
// Shape from an IAM service: a repository method and an external library method share the name
// CreateIdentity. A call on the library's persister must not use the repository method's summary.
import (
	"context"
	"fmt"

	"github.com/ory/kratos/persistence"
)

type Identity struct{ Password string }

type identityService struct{}

func (identityService) CreateIdentity(ctx context.Context, identifier string) (*Identity, error) {
	return &Identity{Password: identifier}, nil
}

type kratosEnhanced struct{ p persistence.Persister }

func (k *kratosEnhanced) createNewIdentity(ctx context.Context, idt *Identity) error {
	err := k.p.CreateIdentity(ctx, idt)
	if err != nil {
		return fmt.Errorf("failed to create identity: %w", err)
	}
	return nil
}
