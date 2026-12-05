<?php
// EXPECT: 1
// implode keeps the joined values.
function audit($logger, $tokens): void
{
    $logger->info('tokens ' . implode(',', $tokens));
}
