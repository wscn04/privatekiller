<?php
// EXPECT: 1
// A heredoc interpolates like a double-quoted string.
function login($logger, $token): void
{
    $message = <<<EOT
    login with $token
    EOT;
    $logger->info($message);
}
