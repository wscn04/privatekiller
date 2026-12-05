<?php
// EXPECT: 1
// Synthetic source; never executed as PHP.
$a = $password; $b = $a; $a = 'ok'; $logger->info($b);
