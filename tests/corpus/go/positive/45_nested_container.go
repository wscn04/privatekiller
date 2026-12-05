// EXPECT: 1
// Synthetic regression: 45_nested_container. No real credentials.
package corpus
import "log"
func example(password string) {
log.Print(map[string]any{"payload": []string{password}})
}
