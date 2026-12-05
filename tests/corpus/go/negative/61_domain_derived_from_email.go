package corpus

// EXPECT: 0
// Shapes from an e-mail validator and an SSO service: only the domain part of the address is
// logged, through a helper whose name says so or a variable named after it.
import (
	"fmt"
	"log"
	"strings"
)

func hostname(mail string) string { return mail[strings.Index(mail, "@")+1:] }

func domainFromEmail(email string) (string, error) { return email[strings.Index(email, "@")+1:], nil }

func check(email string) error {
	log.Print("no reachable MX for domain ", hostname(email))
	domain, err := domainFromEmail(email)
	if err != nil {
		return err
	}
	mxDomain := strings.Split(email, "@")[1]
	log.Print("lookup ", mxDomain)
	return fmt.Errorf("no SSO partner for %s", domain)
}
