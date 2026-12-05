package corpus

// EXPECT: 0
// MR 22 review: an inner map of the same name does not make the outer slice's index a key.
import "log"

func audit(password string) {
    items := []string{password}
    {
        items := map[string]int{}
        _ = items
    }
    for index := range items {
        log.Print(index)
    }
}
