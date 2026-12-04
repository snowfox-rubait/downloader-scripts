import unittest

from edgecourse_offline.vidinfra import LiveKmsSigner, parse_media_playlist, parse_master_playlist, parse_player_config


class Phase4ParsingTests(unittest.TestCase):
    def test_player_key_must_come_from_cfg(self):
        cfg_only = parse_player_config('{"cfg":{"key":"cfgsecretvalue"}}')
        self.assertEqual(len(cfg_only.key), len("cfgsecretvalue"))
        with self.assertRaises(Exception):
            parse_player_config('{"video":{},"key":"notcfgsecretvalue"}')
        mixed = parse_player_config('{"video":{},"key":"wrongkeyvalue1","cfg":{"key":"rightkeyvalue22"}}')
        self.assertEqual(len(mixed.key), len("rightkeyvalue22"))

    def test_player_and_playlists(self):
        cfg = parse_player_config('{"video":{"assets":{"playback":{"hls_url":"https://cdn.example/x/playlist.m3u8?sig=secret"}}},"cfg":{"key":"supersecretvalue"}}')
        self.assertNotIn("supersecretvalue", repr(cfg))
        self.assertNotIn("sig=", cfg.hls_url_shape)
        self.assertEqual(parse_master_playlist('#EXTM3U\n#EXT-X-STREAM-INF:RESOLUTION=1280x720\n720p/media.m3u8')[0].resolution, '1280x720')
        media = parse_media_playlist('#EXTM3U\n#EXT-X-KEY:METHOD=AES-128,URI="https://kms.vidinfra.com/v1/keys?content_id=abc"\nseg.ts')
        self.assertEqual(media.key_method, 'AES-128')
        self.assertNotIn('content_id', media.key_uri_shape)
        with self.assertRaises(Exception):
            LiveKmsSigner().sign('GET', 'https://kms.vidinfra.com/v1/keys')


if __name__ == "__main__":
    unittest.main()
