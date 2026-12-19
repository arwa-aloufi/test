// CCv2 executes in the app page. Only an explicit click may start a request.
export default function ({ parentElement, data, setStateValue, setTriggerValue }) {
  const root = parentElement.querySelector('.wallet');
  if (!root) throw Error('Wallet component HTML is missing.');
  const button = root.querySelector('button');
  const message = root.querySelector('p');
  const say = (text) => {
    message.textContent = text;
  };
  class WalletError extends Error {}
  const fail = (text) => {
    throw new WalletError(text);
  };
  const addr = (value) => {
    if (!/^0x[0-9a-f]{40}$/i.test(value || '') || /^0x0{40}$/i.test(value))
      fail('Invalid wallet address.');
    return value.toLowerCase();
  };
  const registry = '0xc534623b15e4a9fe6e0690e4d56ea619026ccb88';
  const checkRegistry = () => {
    if (addr(data.address) !== registry || (data.registry && addr(data.registry) !== registry))
      fail('Unexpected registry. Only ' + registry + ' is allowed. Reload the application.');
  };
  const provider = () => {
    const ethereum = window.ethereum;
    const found = ethereum?.providers?.find((p) => p.isMetaMask) || ethereum;
    if (!found?.isMetaMask)
      fail('MetaMask was not detected. Open this app in a browser with MetaMask installed.');
    return found;
  };
  const requests = (window.__acrWalletRequests ||= new Map());
  const request = requests.get(data.token) || { busy: false, submitted: null };
  request.listeners ||= new Set();
  requests.set(data.token, request);
  let alive = true,
    generation = 0,
    selectedProvider;
  const rpc = (method, params = []) => selectedProvider.request({ method, params });
  const word = (value) => {
    if (!/^(0x[0-9a-f]{40}|0x[0-9a-f]{64})$/i.test(value || ''))
      fail('Invalid transaction argument.');
    return value.slice(2).padStart(64, '0');
  };
  const encode = (operation, args = []) => {
    const selector = data.selectors[operation];
    if (!/^0x[0-9a-f]{8}$/i.test(selector || '')) fail('Invalid registry function selector.');
    return selector + args.map(word).join('');
  };
  const call = (name, args = []) =>
    rpc('eth_call', [{ to: data.address, data: encode(name, args) }, 'latest']);
  async function current() {
    checkRegistry();
    if (BigInt(await rpc('eth_chainId')) !== BigInt(data.chain))
      fail('Select Ethereum Sepolia in MetaMask.');
    const account = addr((await rpc('eth_accounts'))[0]);
    if ((await rpc('eth_getCode', [data.address, 'latest'])) === '0x')
      fail('Registry not found on Sepolia.');
    const [admin, issuer] = await Promise.all([call('admin'), call('issuer', [account])]);
    return {
      account,
      admin: addr('0x' + admin.slice(-40)) === account,
      issuer: BigInt(issuer) === 1n,
    };
  }
  async function preflight(wallet) {
    if (data.expected_account && wallet.account !== addr(data.expected_account))
      fail(
        data.operation === 'revoke'
          ? 'Connect the original issuing university wallet.'
          : 'Connect the same wallet verified for this request.'
      );
    if (data.role === 'admin' && !wallet.admin)
      fail('The connected wallet is not the registry administrator.');
    if (data.role === 'issuer' && !wallet.issuer)
      fail('The connected wallet is not an authorized university.');
    if (data.operation === 'add' || data.operation === 'remove') {
      const authorized = BigInt(await call('issuer', [data.args[0]])) === 1n;
      if (authorized === (data.operation === 'add'))
        fail(
          authorized
            ? 'University already authorized. No transaction needed.'
            : 'University is not authorized. No removal needed.'
        );
    }
    if (data.operation === 'issue') {
      const state = Number(BigInt(await call('verify', data.args)));
      if (state !== 0)
        fail(
          {
            1: 'Credential ID conflicts with a different document.',
            2: 'Credential is revoked. It cannot be reissued.',
            3: 'Certificate already registered. No transaction needed.',
          }[state] || 'Unexpected credential state.'
        );
    }
  }
  if (data.mode === 'issue_start') {
    button.textContent = 'Issue certificate';
    try {
      selectedProvider = provider();
    } catch (error) {
      say(error.message);
    }
    if (data.error) {
      request.preparing = false;
      request.userInitiated = false;
      say(data.error);
    } else say('One action prepares the certificate and requests MetaMask transaction approval.');
    button.disabled = request.busy || !!request.preparing || !!request.submitted;
    button.onclick = async () => {
      if (!alive || request.busy || request.preparing || request.submitted) return;
      request.busy = true;
      button.disabled = true;
      try {
        selectedProvider ||= provider();
        const wallet = await current();
        await preflight(wallet);
        if (!alive) return;
        request.preparing = true;
        request.userInitiated = true;
        say('Preparing the certificate. MetaMask approval will follow…');
        setTriggerValue('prepare', { token: data.token, account: wallet.account });
      } catch (error) {
        if (alive)
          say(
            error instanceof WalletError
              ? error.message
              : 'Unable to start issuance. Check the verified wallet and Sepolia.'
          );
      } finally {
        request.busy = false;
        if (alive) button.disabled = !!request.preparing || !!request.submitted;
      }
    };
    return () => {
      alive = false;
      button.onclick = null;
    };
  }
  if (data.mode === 'verify') {
    const checks = (window.__acrWalletChecks ||= new Map());
    const state = checks.get(data.token) || { busy: false, proof: null, listeners: new Set() };
    checks.set(data.token, state);
    button.textContent = 'Connect & verify wallet';
    const publish = () => {
      if (!alive) return;
      button.disabled = state.busy;
      setStateValue('wallet', state.proof);
      if (state.proof)
        say('Wallet ownership verified. Registry permissions are checked by the application.');
    };
    const invalidate = () => {
      generation += 1;
      state.proof = null;
      for (const listener of state.listeners) listener();
      if (alive) say('Wallet or network changed. Connect and verify again to unlock this service.');
    };
    let listeningProvider;
    const listen = () => {
      if (listeningProvider === selectedProvider) return;
      for (const event of ['accountsChanged', 'chainChanged', 'disconnect']) {
        listeningProvider?.removeListener?.(event, invalidate);
        selectedProvider?.on?.(event, invalidate);
      }
      listeningProvider = selectedProvider;
    };
    state.listeners.add(publish);
    try {
      selectedProvider = provider();
      say('Connect your wallet and approve a gas-free ownership message to continue.');
    } catch (error) {
      say(error.message);
    }
    listen();
    button.disabled = state.busy;
    // On remount, only inspect existing permissions/accounts; never open MetaMask automatically.
    if (state.proof) {
      current()
        .then((wallet) => {
          if (!alive) return;
          if (wallet.account !== state.proof?.account || !wallet[data.role]) invalidate();
          else publish();
        })
        .catch(() => {
          if (alive) invalidate();
        });
    }
    button.onclick = async () => {
      if (!alive || state.busy) return;
      state.busy = true;
      button.disabled = true;
      let stage = 'connection';
      try {
        selectedProvider ||= provider();
        listen();
        if (!['admin', 'issuer'].includes(data.role) || !data.message || data.chain !== '0xaa36a7')
          fail('Invalid wallet verification request.');
        if (Date.now() / 1000 >= data.expires)
          fail('Wallet verification expired. Refresh the page to connect again.');
        await rpc('eth_requestAccounts');
        stage = 'network switch';
        if (BigInt(await rpc('eth_chainId')) !== BigInt(data.chain))
          await rpc('wallet_switchEthereumChain', [{ chainId: data.chain }]);
        const version = generation;
        const wallet = await current();
        await preflight(wallet);
        stage = 'ownership verification';
        say(
          'Approve the gas-free verification message in MetaMask. This does not issue a transaction.'
        );
        const hex =
          '0x' +
          Array.from(new TextEncoder().encode(data.message), (byte) =>
            byte.toString(16).padStart(2, '0')
          ).join('');
        const signature = await rpc('personal_sign', [hex, wallet.account]);
        const again = await current();
        await preflight(again);
        if (!alive || version !== generation || wallet.account !== again.account)
          fail('Wallet or network changed. Connect and verify again.');
        if (!/^0x[0-9a-f]{130}$/i.test(signature || ''))
          fail('Invalid wallet ownership signature.');
        state.proof = { token: data.token, account: wallet.account, chain: data.chain, signature };
      } catch (error) {
        state.proof = null;
        if (alive) {
          if (error instanceof WalletError) say(error.message);
          else if (error.code === 4001)
            say(`MetaMask ${stage} rejected. This service remains locked.`);
          else if (error.code === -32002)
            say('A MetaMask request is already pending. Complete or reject it in MetaMask.');
          else say('Wallet verification unavailable. Check MetaMask and the Sepolia network.');
        }
      } finally {
        state.busy = false;
        for (const listener of state.listeners) listener();
      }
    };
    return () => {
      alive = false;
      state.listeners.delete(publish);
      button.onclick = null;
      for (const event of ['accountsChanged', 'chainChanged', 'disconnect'])
        listeningProvider?.removeListener?.(event, invalidate);
    };
  }
  function changed() {
    generation += 1;
    if (alive) say('Wallet or network changed. Permissions will be checked again before signing.');
  }
  try {
    selectedProvider = provider();
    say('Ready. Connect your wallet and approve only the intended registry transaction.');
  } catch (error) {
    say(error.message);
  }
  for (const event of ['accountsChanged', 'chainChanged', 'disconnect'])
    selectedProvider?.on?.(event, changed);
  const refresh = () => {
    if (!alive) return;
    button.disabled = request.busy || !!request.submitted;
    if (request.submitted) {
      say('Transaction submitted. Check its confirmation in the workspace.');
      setStateValue('tx', request.submitted);
    }
  };
  request.listeners.add(refresh);
  refresh();
  button.onclick = async () => {
    if (!alive || request.busy || request.submitted) return;
    request.busy = true;
    button.disabled = true;
    let stage = 'connection';
    try {
      selectedProvider ||= provider();
      if (!['add', 'remove', 'issue', 'revoke'].includes(data.operation))
        fail('Unsupported registry operation.');
      if (data.chain !== '0xaa36a7') fail('This application requires Sepolia.');
      checkRegistry();
      say('Requesting MetaMask connection…');
      await rpc('eth_requestAccounts');
      stage = 'network switch';
      if (BigInt(await rpc('eth_chainId')) !== BigInt(data.chain)) {
        await rpc('wallet_switchEthereumChain', [{ chainId: data.chain }]);
      }
      stage = 'permission check';
      const version = generation;
      const wallet = await current();
      await preflight(wallet);
      const tx = {
        from: wallet.account,
        to: registry,
        data: encode(data.operation, data.args),
        value: '0x0',
        chainId: data.chain,
      };
      if (data.calldata && tx.data.toLowerCase() !== data.calldata.toLowerCase())
        fail('Transaction data differs from the reviewed request. Reload the request.');
      say('Checking permissions and simulating the transaction…');
      await rpc('eth_estimateGas', [tx]);
      const again = await current();
      await preflight(again);
      if (!alive || version !== generation || again.account !== wallet.account)
        fail('Wallet or network changed. Review the request and retry deliberately.');
      stage = 'transaction approval';
      say('Approve the transaction in MetaMask…');
      const hash = await rpc('eth_sendTransaction', [tx]);
      if (!/^0x[0-9a-f]{64}$/i.test(hash || ''))
        fail('Unexpected transaction hash. Check MetaMask activity before retrying.');
      request.submitted = { hash, account: wallet.account, token: data.token };
      // Save before triggering a Python rerun. A remount cannot send this request twice.
      // A newer mount may own the UI while this original promise is completing.
      for (const listener of request.listeners) listener();
    } catch (error) {
      if (alive) {
        if (error instanceof WalletError) say(error.message);
        else if (error.code === 4001)
          say(`MetaMask ${stage} rejected. Your prepared document is preserved.`);
        else if (error.code === -32002)
          say('A MetaMask request is already pending. Open MetaMask to complete or reject it.');
        else if (error.code === 4902)
          say(
            'Sepolia is unavailable in this wallet. Enable the Sepolia test network in MetaMask.'
          );
        else if (error.code === 4900 || error.code === 4901)
          say('Wallet disconnected or network unavailable. Reconnect to Sepolia.');
        else if (/insufficient funds/i.test(error.message || ''))
          say('Insufficient Sepolia ETH for gas. Fund the selected test wallet.');
        else
          say(
            `Wallet ${stage} failed. Check MetaMask activity and network connectivity before retrying.`
          );
      }
    } finally {
      request.busy = false;
      for (const listener of request.listeners) listener();
    }
  };
  if (
    data.resume_issue &&
    request.userInitiated &&
    request.preparing &&
    !request.submitted &&
    !request.busy
  ) {
    // Continue ONLY a click remembered in this browser page, never a fresh mount/rerun.
    request.userInitiated = false;
    request.preparing = false;
    void button.onclick();
  }
  return () => {
    alive = false;
    request.listeners.delete(refresh);
    button.onclick = null;
    for (const event of ['accountsChanged', 'chainChanged', 'disconnect'])
      selectedProvider?.removeListener?.(event, changed);
  };
}
