package corpus

// EXPECT: 0
// MR 22 review: a map literal's range key holds its keys only, not the password among its values.
import "log"

func audit(password string) {
    for key := range map[string]string{"ok": password} {
        log.Print(key)
    }
}
