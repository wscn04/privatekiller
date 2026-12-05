package corpus

// EXPECT: 3
// A named closure that logs a parameter of the function around it: the caller passing sensitive
// data is still reported, next to a closure parameter flowing into the same log call.
import "log"

func describe(value string) {
	logf := func() {
		log.Print(value)
	}
	logf()
}

func describeWithPrefix(value string) {
	logf := func(prefix string) {
		log.Print(prefix + value)
	}
	logf("value: ")
}

func report(subject string) {
	logf := func(detail string) {
		log.Print(subject + detail)
	}
	logf("x")
}

func caller(password string, token string, email string) {
	describe(password)
	describeWithPrefix(token)
	report(email)
}
