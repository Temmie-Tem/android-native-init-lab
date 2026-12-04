"""Offline comparison of the ten-minute owner's original-N return admission."""
from unittest import mock

import s22plus_mainline_auto_recovery_v1 as auto
import s22plus_mainline_session_v1 as session
import s22plus_mainline_wifi_ten_v1 as owner
from s22plus_native_session_v3 import Step
from test_s22plus_automatic_recovery import WindowTests, measured_ticket


class WifiWindowTests(WindowTests):
    def test_normal_a_uses_same_epoch_new_generation_and_earliest_deadline(self):
        image=self.request['N']
        image.update(schema=owner.profile.LONG_SCHEMA,profile=owner.profile.PROFILE,
                     ap={'sha256':'1'*64},qualification={'sha256':'2'*64})
        with mock.patch.object(owner,'AP_SHA','1'*64),mock.patch.object(owner,'DESCRIPTOR_SHA','2'*64):
            self.native()
            limit=self.now+930_000_000_000
            later=limit+480_000_000_000
            with mock.patch.object(session,'return_request',return_value={'deadline_ns':later}):
                self.assertEqual(session.arrival_deadline(self.adapter,Step('install-android','transfer','A'),self.request),limit)
            old=measured_ticket(self.root,'same',100); new=measured_ticket(self.root,'new',101)
            with self.assertRaises(ValueError):
                auto.wifi_normal_deadline(self.adapter,self.request,later,ticket=old)
            self.assertEqual(auto.wifi_normal_deadline(self.adapter,self.request,later,ticket=new),limit)
            self.assertEqual(auto.wifi_normal_deadline(self.adapter,self.request,limit-1,ticket=new),limit-1)
            with self.assertRaises(ValueError):
                auto.wifi_normal_deadline(self.adapter,self.request,later,ticket=new,epoch='changed-epoch')
            # The automatic recovery path uses the same durable native intent even after grant expiry.
            receipt=auto.publish(self.root/'wifi-return-window.json', auto.window(self.adapter,self.request))
            with mock.patch.object(auto,'clock',return_value=limit-1):
                auto.admit_ticket(self.adapter,self.request,receipt,new)
            with mock.patch.object(auto,'clock',return_value=limit):
                with self.assertRaises(ValueError):
                    auto.admit_ticket(self.adapter,self.request,receipt,new)

    def test_consumed_temperature_profiles_are_historical_only(self):
        for candidate in (owner.FIRST, owner.WARM):
            with self.subTest(ap=candidate.ap):
                image = dict(schema=owner.profile.LONG_SCHEMA, profile=owner.profile.PROFILE,
                             ap={'sha256':candidate.ap}, qualification={'sha256':candidate.descriptor})
                self.assertEqual(owner.candidate_for(image), candidate)
                self.assertEqual(owner.exact_arrival_span(image), 930_000_000_000)
                with self.assertRaisesRegex(ValueError, 'consumed ten-minute candidate'):
                    owner.validate(owner.profile.ROOT, {'N':image})
                with self.assertRaises(ValueError):
                    owner.exact_arrival_span(dict(image, qualification={'sha256':owner.DESCRIPTOR_SHA}))
