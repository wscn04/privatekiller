package corpus

// EXPECT: 1
// A method on a service logs its parameter.
import "log"

type auditor struct{ prefix string }

func (a *auditor) record(detail string) {
	log.Print(a.prefix, detail)
}

func invite(a *auditor, email string) {
	a.record(email)
}
