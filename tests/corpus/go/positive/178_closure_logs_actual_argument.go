package p

// EXPECT: 1
import "log"

func audit(password string) {
    func(x string) { log.Print(x) }(password)
}
