module.exports = ({ config }) => {
  if (process.env.EXPO_PUBLIC_STATEBOUND_PRIVATE_TEST !== '1') return config;
  return {
    ...config,
    name: 'Statebound Test',
    scheme: 'statebound-private-test',
    android: { ...config.android, package: 'com.statebound.privatetest' },
  };
};
