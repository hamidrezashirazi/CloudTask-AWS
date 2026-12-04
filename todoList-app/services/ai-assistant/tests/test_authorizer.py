"""
Tests for the Cognito JWT authorizer.

Verifies:
- token_use must be 'id' (access tokens are rejected)
- audience (aud claim) must equal COGNITO_CLIENT_ID
- issuer must be this user pool
- otherwise valid tokens still produce an Allow policy
- the connection's userID is the token's 'sub' (same identity the REST API uses),
  never the email
"""
import json
import os
import sys
import unittest
from unittest.mock import patch

os.environ['COGNITO_USER_POOL_ID'] = 'us-east-1_test'
os.environ['COGNITO_REGION'] = 'us-east-1'
os.environ['COGNITO_CLIENT_ID'] = 'client-abc-123'

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from authorizer import handler  # noqa: E402

SUB = '79e9a9de-20c1-70db-465f-6070a097a833'
ISSUER = 'https://cognito-idp.us-east-1.amazonaws.com/us-east-1_test'


def _event(token):
    return {
        'methodArn': 'arn:aws:execute-api:us-east-1:111:abc/production/$connect',
        'queryStringParameters': {'token': token} if token else {},
    }


class TestAuthorizer(unittest.TestCase):

    @patch.object(handler, '_get_public_key')
    @patch('authorizer.handler.jwt.get_unverified_header')
    @patch('authorizer.handler.jwt.decode')
    def test_id_token_with_correct_aud_is_allowed(self, mock_decode, mock_header, mock_key):
        mock_header.return_value = {'kid': 'k1'}
        mock_decode.return_value = {
            'token_use': 'id',
            'aud': 'client-abc-123',
            'sub': SUB,
            'email': 'u@e.com',
        }
        result = handler.lambda_handler(_event('tok'), None)
        self.assertEqual(result['policyDocument']['Statement'][0]['Effect'], 'Allow')
        # identity must be the immutable sub, matching main-service (todos are keyed by sub)
        self.assertEqual(result['context']['userID'], SUB)
        self.assertEqual(result['principalId'], SUB)

    @patch.object(handler, '_get_public_key')
    @patch('authorizer.handler.jwt.get_unverified_header')
    @patch('authorizer.handler.jwt.decode')
    def test_decode_checks_audience_and_issuer(self, mock_decode, mock_header, mock_key):
        mock_header.return_value = {'kid': 'k1'}
        mock_decode.return_value = {'token_use': 'id', 'aud': 'client-abc-123', 'sub': SUB}
        handler.lambda_handler(_event('tok'), None)
        kwargs = mock_decode.call_args.kwargs
        self.assertEqual(kwargs['audience'], 'client-abc-123')
        self.assertEqual(kwargs['issuer'], ISSUER)
        self.assertEqual(kwargs['algorithms'], ['RS256'])

    @patch.object(handler, '_get_public_key')
    @patch('authorizer.handler.jwt.get_unverified_header')
    @patch('authorizer.handler.jwt.decode')
    def test_token_without_sub_is_denied(self, mock_decode, mock_header, mock_key):
        mock_header.return_value = {'kid': 'k1'}
        mock_decode.return_value = {'token_use': 'id', 'aud': 'client-abc-123', 'email': 'u@e.com'}
        result = handler.lambda_handler(_event('tok'), None)
        self.assertEqual(result['policyDocument']['Statement'][0]['Effect'], 'Deny')

    @patch.object(handler, '_get_public_key')
    @patch('authorizer.handler.jwt.get_unverified_header')
    @patch('authorizer.handler.jwt.decode')
    def test_access_token_is_denied(self, mock_decode, mock_header, mock_key):
        mock_header.return_value = {'kid': 'k1'}
        mock_decode.return_value = {
            'token_use': 'access',
            'aud': 'client-abc-123',
            'sub': SUB,
            'email': 'u@e.com',
        }
        result = handler.lambda_handler(_event('tok'), None)
        self.assertEqual(result['policyDocument']['Statement'][0]['Effect'], 'Deny')

    def test_missing_token_is_denied(self):
        result = handler.lambda_handler(_event(None), None)
        self.assertEqual(result['policyDocument']['Statement'][0]['Effect'], 'Deny')


if __name__ == '__main__':
    unittest.main()
