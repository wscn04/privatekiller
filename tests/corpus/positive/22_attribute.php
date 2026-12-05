<?php
// EXPECT: 1
// Synthetic source; never executed as PHP.
class User { #[Sensitive] public string $value; public function audit($logger) { $logger->info($this->value); } }
