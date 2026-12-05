<?php
// EXPECT: 1
// The loop variable is an element of the sensitive collection.
function rotate($logger, $apiKeys): void
{
    foreach ($apiKeys as $current) {
        $logger->info('rotating ' . $current);
    }
}
