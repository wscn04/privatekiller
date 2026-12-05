<?php
// EXPECT: 1
// Property flagged only by @sensitive annotation; name alone would not match.
class Profile
{
    /** @sensitive national identifier */
    private string $nid;

    public function log($logger): void
    {
        $logger->info('profile', ['id' => $this->nid]);
    }
}
