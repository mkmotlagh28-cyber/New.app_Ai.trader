import 'dart:convert';
import 'dart:io';

import 'package:flutter/material.dart';

void main() => runApp(const AigentApp());

class AigentApp extends StatelessWidget {
  const AigentApp({super.key});

  @override
  Widget build(BuildContext context) => MaterialApp(
        title: 'Aigent Crypto',
        debugShowCheckedModeBanner: false,
        theme: ThemeData(
          brightness: Brightness.dark,
          colorScheme: ColorScheme.fromSeed(
            seedColor: const Color(0xff54d6a0),
            brightness: Brightness.dark,
            surface: const Color(0xff151a2e),
          ),
          scaffoldBackgroundColor: const Color(0xff0c1020),
          useMaterial3: true,
        ),
        home: const DashboardPage(),
      );
}

class DashboardPage extends StatefulWidget {
  const DashboardPage({super.key});

  @override
  State<DashboardPage> createState() => _DashboardPageState();
}

class _DashboardPageState extends State<DashboardPage> {
  final _apiController = TextEditingController(text: 'http://127.0.0.1:8765');
  final _tokenController = TextEditingController();
  final _symbolController = TextEditingController(text: 'BTCUSDT');
  final _chatController = TextEditingController();
  String _exchange = 'binance';
  String _marketType = 'spot';
  String _interval = '15m';
  int _selectedTab = 0;
  Map<String, dynamic>? _result;
  String? _error;
  bool _loading = false;
  bool _backtestLoading = false;
  bool _aiConfigured = false;
  bool _chatLoading = false;
  Map<String, dynamic>? _backtestResult;
  String? _backtestError;
  List<Map<String, dynamic>> _connections = [];
  final Map<String, String> _balances = {};
  final List<Map<String, String>> _messages = [
    {'role': 'assistant', 'text': 'سلام! برای گفتگو، آدرس امن سرویس و توکن دسترسی را تنظیم کنید.'},
  ];

  static const _supportedExchanges = <Map<String, dynamic>>[
    {'id': 'binance', 'name': 'Binance', 'markets': ['spot', 'swap']},
    {'id': 'toobit', 'name': 'Toobit', 'markets': ['spot', 'swap']},
    {'id': 'lbank', 'name': 'LBank', 'markets': ['spot']},
  ];

  @override
  void initState() {
    super.initState();
    _loadStatus();
  }

  @override
  void dispose() {
    _apiController.dispose();
    _tokenController.dispose();
    _symbolController.dispose();
    _chatController.dispose();
    super.dispose();
  }

  Uri _endpoint(String path, [Map<String, String>? query]) {
    final base = _apiController.text.trim().replaceFirst(RegExp(r'/+$'), '');
    return Uri.parse('$base$path').replace(queryParameters: query);
  }

  Future<Map<String, dynamic>> _request(
    String method,
    String path, {
    Map<String, String>? query,
    Map<String, dynamic>? body,
    bool authenticated = false,
  }) async {
    final client = HttpClient();
    try {
      final endpoint = _endpoint(path, query);
      if (authenticated &&
          endpoint.scheme != 'https' &&
          !{'localhost', '127.0.0.1', '::1'}.contains(endpoint.host)) {
        throw const FormatException(
            'Authenticated requests require HTTPS outside localhost.');
      }
      final request = await client.openUrl(method, endpoint);
      if (authenticated) {
        request.headers.set(
          HttpHeaders.authorizationHeader,
          'Bearer ${_tokenController.text.trim()}',
        );
      }
      if (body != null) {
        request.headers.contentType = ContentType.json;
        request.write(jsonEncode(body));
      }
      final response = await request.close();
      final text = await response.transform(utf8.decoder).join();
      final decoded = text.isEmpty ? <String, dynamic>{} : jsonDecode(text) as Map<String, dynamic>;
      if (response.statusCode < 200 || response.statusCode >= 300) {
        throw Exception(decoded['error'] ?? 'Request failed (${response.statusCode})');
      }
      return decoded;
    } finally {
      client.close();
    }
  }

  Future<void> _loadStatus() async {
    try {
      final status = await _request('GET', '/api/status');
      if (mounted) setState(() => _aiConfigured = status['ai_configured'] == true);
    } catch (_) {
      if (mounted) setState(() => _aiConfigured = false);
    }
  }

  Future<void> _loadConnections() async {
    try {
      final result = await _request('GET', '/api/exchanges', authenticated: true);
      if (mounted) {
        setState(() => _connections = (result['connections'] as List<dynamic>)
            .cast<Map<String, dynamic>>());
      }
    } catch (error) {
      if (mounted) _showMessage('دریافت اتصال‌ها ناموفق بود: $error');
    }
  }

  Future<void> _loadBalance(String exchange, String marketType) async {
    final key = '$exchange:$marketType';
    try {
      final result = await _request(
        'GET',
        '/api/exchanges/balance',
        authenticated: true,
        query: {'exchange': exchange, 'market_type': marketType},
      );
      final balances = (result['balances'] as Map<String, dynamic>)
          .entries
          .map((entry) => '${entry.key}: ${entry.value}')
          .join(' · ');
      if (mounted) setState(() => _balances[key] = balances.isEmpty ? 'موجودی صفر' : balances);
    } catch (error) {
      if (mounted) _showMessage('دریافت موجودی ناموفق بود: $error');
    }
  }

  void _showMessage(String message) {
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(message)));
  }

  Future<void> _connectExchange(String exchange, String marketType) async {
    final keyController = TextEditingController();
    final secretController = TextEditingController();
    final formKey = GlobalKey<FormState>();
    final accepted = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text('اتصال ${exchange.toUpperCase()} · $marketType'),
        content: Form(
          key: formKey,
          child: SizedBox(
            width: 420,
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                const Text(
                  'فقط کلید Read-only را وارد کنید. مجوز معامله و برداشت را فعال نکنید. '
                  'کلید فقط با HTTPS به سرور شما ارسال و در آن‌جا رمزگذاری می‌شود.',
                ),
                const SizedBox(height: 16),
                TextFormField(
                  controller: keyController,
                  decoration: const InputDecoration(labelText: 'API Key', border: OutlineInputBorder()),
                  validator: (value) => value == null || value.trim().isEmpty ? 'وارد کردن کلید الزامی است' : null,
                ),
                const SizedBox(height: 12),
                TextFormField(
                  controller: secretController,
                  obscureText: true,
                  decoration: const InputDecoration(labelText: 'API Secret', border: OutlineInputBorder()),
                  validator: (value) => value == null || value.trim().isEmpty ? 'وارد کردن Secret الزامی است' : null,
                ),
              ],
            ),
          ),
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(context, false), child: const Text('انصراف')),
          FilledButton(
            onPressed: () {
              if (formKey.currentState!.validate()) Navigator.pop(context, true);
            },
            child: const Text('آزمون و اتصال فقط‌خواندنی'),
          ),
        ],
      ),
    );
    if (accepted == true) {
      try {
        final response = await _request(
          'POST',
          '/api/exchanges/connect',
          authenticated: true,
          body: {
            'exchange': exchange,
            'market_type': marketType,
            'api_key': keyController.text.trim(),
            'secret': secretController.text.trim(),
          },
        );
        if (mounted) {
          _showMessage('اتصال ${response['exchange']} برقرار شد؛ مجوز فقط‌خواندنی.');
          await _loadConnections();
          await _loadBalance(exchange, marketType);
        }
      } catch (error) {
        if (mounted) _showMessage('اتصال ناموفق بود: $error');
      }
    }
    keyController.dispose();
    secretController.dispose();
  }

  Future<void> _disconnectExchange(String exchange, String marketType) async {
    try {
      await _request(
        'DELETE',
        '/api/exchanges',
        authenticated: true,
        query: {'exchange': exchange, 'market_type': marketType},
      );
      if (mounted) setState(() => _balances.remove('$exchange:$marketType'));
      await _loadConnections();
    } catch (error) {
      if (mounted) _showMessage('حذف اتصال ناموفق بود: $error');
    }
  }

  Future<void> _sendChat() async {
    final message = _chatController.text.trim();
    if (message.isEmpty || _chatLoading) return;
    setState(() {
      _messages.add({'role': 'user', 'text': message});
      _chatController.clear();
      _chatLoading = true;
    });
    try {
      final response = await _request(
        'POST',
        '/api/chat',
        authenticated: true,
        body: {'message': message},
      );
      if (mounted) {
        setState(() => _messages.add({
              'role': 'assistant',
              'text': response['reply'].toString(),
            }));
      }
    } catch (error) {
      if (mounted) {
        setState(() => _messages.add({
              'role': 'assistant',
              'text': 'خطا در دریافت پاسخ: $error',
            }));
      }
    } finally {
      if (mounted) setState(() => _chatLoading = false);
    }
  }

  Future<void> _analyze() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    final symbol = _symbolController.text.trim().toUpperCase();
    try {
      final result = await _request(
        'GET',
        '/api/signals',
        query: {
          'symbol': symbol,
          'exchange': _exchange,
          'interval': _interval,
          'market_type': _marketType,
        },
        authenticated: _aiConfigured,
      );
      if (!mounted) return;
      setState(() => _result = result);
    } catch (error) {
      if (!mounted) return;
      setState(() => _error = 'Cannot load analysis: $error');
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _runBacktest() async {
    setState(() {
      _backtestLoading = true;
      _backtestError = null;
      _backtestResult = null;
    });
    try {
      final result = await _request(
        'GET',
        '/api/backtest',
        query: {
          'symbol': _symbolController.text.trim().toUpperCase(),
          'exchange': _exchange,
          'interval': _interval,
          'market_type': _marketType,
          'limit': '500',
          'fee_bps': '5',
        },
      );
      if (mounted) setState(() => _backtestResult = result);
    } catch (error) {
      if (mounted) setState(() => _backtestError = 'Backtest failed: $error');
    } finally {
      if (mounted) setState(() => _backtestLoading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    const titles = ['Aigent Crypto', 'تنظیمات و اتصال صرافی', 'گفتگو با دستیار'];
    final side = _result?['side'];
    final color = side == 'LONG'
        ? const Color(0xff54d6a0)
        : side == 'SHORT'
            ? const Color(0xffff7787)
            : Colors.amber;
    return Scaffold(
      appBar: AppBar(
        title: Text(titles[_selectedTab]),
        actions: [
          Padding(
            padding: const EdgeInsets.only(right: 16),
            child: const Chip(
              label: Text('SIGNALS ONLY'),
              backgroundColor: Color(0xff203b36),
            ),
          ),
        ],
      ),
      body: Center(
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 960),
          child: _selectedTab == 1
              ? _settingsView()
              : _selectedTab == 2
                  ? _chatView()
                  : ListView(
            padding: const EdgeInsets.all(20),
            children: [
              _card(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text('Market workspace',
                        style: TextStyle(fontSize: 22, fontWeight: FontWeight.bold)),
                    const SizedBox(height: 16),
                    TextField(
                      controller: _apiController,
                      decoration: const InputDecoration(
                        labelText: 'Analysis service URL',
                        border: OutlineInputBorder(),
                      ),
                    ),
                    const SizedBox(height: 12),
                    Wrap(
                      spacing: 12,
                      runSpacing: 12,
                      crossAxisAlignment: WrapCrossAlignment.center,
                      children: [
                        SizedBox(
                          width: 180,
                          child: TextField(
                            controller: _symbolController,
                            textCapitalization: TextCapitalization.characters,
                            decoration: const InputDecoration(
                              labelText: 'Symbol',
                              hintText: 'BTCUSDT',
                              border: OutlineInputBorder(),
                            ),
                          ),
                        ),
                        _dropdown('Exchange', _exchange, ['binance', 'toobit', 'lbank'],
                            (value) => setState(() => _exchange = value)),
                        _dropdown('Market', _marketType, ['spot', 'swap'],
                            (value) => setState(() => _marketType = value)),
                        _dropdown('Timeframe', _interval,
                            ['1m', '5m', '15m', '30m', '1h', '4h', '1d'],
                            (value) => setState(() => _interval = value)),
                        FilledButton.icon(
                          onPressed: _loading ? null : _analyze,
                          icon: const Icon(Icons.analytics_outlined),
                          label: Text(_loading ? 'Analyzing…' : 'Analyze'),
                        ),
                      ],
                    ),
                    const SizedBox(height: 12),
                    const Text(
                      'Live order placement is disabled. This workspace provides analysis and signals only.',
                      style: TextStyle(color: Colors.amber),
                    ),
                  ],
                ),
              ),
              if (_error != null)
                _card(child: Text(_error!, style: const TextStyle(color: Colors.redAccent))),
              if (_result != null) ...[
                _card(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        mainAxisAlignment: MainAxisAlignment.spaceBetween,
                        children: [
                          Text('${_result!['symbol']} · ${_result!['exchange']} · '
                              '${_result!['market_type']} · ${_result!['interval']}',
                              style: const TextStyle(
                                  fontSize: 20, fontWeight: FontWeight.bold)),
                          Text(_result!['side'],
                              style: TextStyle(
                                  color: color,
                                  fontSize: 20,
                                  fontWeight: FontWeight.bold)),
                        ],
                      ),
                      const SizedBox(height: 8),
                      Text('Price  ${(_result!['price'] as num).toStringAsFixed(4)}'
                          '     Confidence  ${_result!['confidence']}%'),
                      const SizedBox(height: 16),
                      SizedBox(
                        height: 220,
                        child: CustomPaint(
                          painter: CandleChartPainter(
                            (_result!['candles'] as List<dynamic>)
                                .cast<Map<String, dynamic>>(),
                          ),
                          child: const SizedBox.expand(),
                        ),
                      ),
                      const SizedBox(height: 12),
                      _indicatorRow('EMA 9', _result!['indicators']['ema_9']),
                      _indicatorRow('EMA 21', _result!['indicators']['ema_21']),
                      _indicatorRow('RSI 14', _result!['indicators']['rsi_14']),
                      _indicatorRow('MACD', _result!['indicators']['macd_line']),
                    ],
                  ),
                ),
                _card(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const Text('Historical backtest',
                          style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold)),
                      const SizedBox(height: 8),
                      const Text(
                        'Rule-based EMA 9/21 and RSI 14; up to 500 candles, one-candle horizon, '
                        'with an assumed 5 bps fee per side. No orders are placed.',
                      ),
                      const SizedBox(height: 12),
                      FilledButton.icon(
                        onPressed: _backtestLoading ? null : _runBacktest,
                        icon: const Icon(Icons.history),
                        label: Text(_backtestLoading ? 'Testing…' : 'Run backtest'),
                      ),
                      if (_backtestError != null) ...[
                        const SizedBox(height: 8),
                        Text(_backtestError!, style: const TextStyle(color: Colors.redAccent)),
                      ],
                      if (_backtestResult != null) ...[
                        const SizedBox(height: 12),
                        Text(
                          '${_backtestResult!['symbol']} · ${_backtestResult!['exchange']} · '
                          '${_backtestResult!['market_type']} · ${_backtestResult!['interval']}',
                        ),
                        Text(
                          'Signals: ${_backtestResult!['signals']}   '
                          'Win rate: ${(_backtestResult!['win_rate_pct'] as num).toStringAsFixed(1)}%   '
                          'Average net return: '
                          '${(_backtestResult!['average_net_return_pct'] as num).toStringAsFixed(3)}%',
                        ),
                        Text(_backtestResult!['warning'].toString(),
                            style: const TextStyle(color: Colors.amber)),
                      ],
                    ],
                  ),
                ),
                _card(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const Text('Analysis team',
                          style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold)),
                      const SizedBox(height: 8),
                      for (final agent in (_result!['team'] as List<dynamic>))
                        ListTile(
                          dense: true,
                          contentPadding: EdgeInsets.zero,
                          leading: const Icon(Icons.hub_outlined, color: Color(0xff54d6a0)),
                          title: Text(agent['agent'].toString()),
                          trailing: Text(agent['vote'].toString()),
                          subtitle: agent['reason'] == null
                              ? null
                              : Text(agent['reason'].toString()),
                        ),
                      Text(_result!['warning'].toString(),
                          style: const TextStyle(color: Colors.white70)),
                    ],
                  ),
                ),
              ],
              _card(
                child: ListTile(
                  contentPadding: EdgeInsets.zero,
                  leading: Icon(Icons.chat_bubble_outline, color: Color(0xff54d6a0)),
                  title: Text('Assistant'),
                  subtitle: Text(
                    _aiConfigured
                        ? 'تحلیل‌گرهای Gemini روی سرور فعال هستند.'
                        : 'برای فعال‌شدن چت و تحلیل‌گرهای Gemini، کلید را فقط در تنظیمات محیطی VPS ثبت کنید.',
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
      bottomNavigationBar: NavigationBar(
        selectedIndex: _selectedTab,
        onDestinationSelected: (index) {
          setState(() => _selectedTab = index);
          if (index == 1 && _tokenController.text.isNotEmpty) _loadConnections();
          if (index == 1) _loadStatus();
        },
        destinations: const [
          NavigationDestination(icon: Icon(Icons.show_chart), label: 'تحلیل'),
          NavigationDestination(icon: Icon(Icons.settings), label: 'تنظیمات'),
          NavigationDestination(icon: Icon(Icons.chat), label: 'گفتگو'),
        ],
      ),
    );
  }

  Widget _settingsView() => ListView(
        padding: const EdgeInsets.all(20),
        children: [
          _card(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text('اتصال امن به سرویس شخصی',
                    style: TextStyle(fontSize: 20, fontWeight: FontWeight.bold)),
                const SizedBox(height: 14),
                TextField(
                  controller: _apiController,
                  decoration: const InputDecoration(
                    labelText: 'آدرس سرویس VPS (HTTPS)',
                    hintText: 'https://your-server.example.com',
                    border: OutlineInputBorder(),
                  ),
                ),
                const SizedBox(height: 12),
                TextField(
                  controller: _tokenController,
                  obscureText: true,
                  decoration: const InputDecoration(
                    labelText: 'توکن دسترسی سرویس',
                    border: OutlineInputBorder(),
                  ),
                ),
                const SizedBox(height: 8),
                const Text(
                  'توکن را فقط روی VPS با نام AIGENT_ACCESS_TOKEN تنظیم کنید. '
                  'در نسخهٔ فعلی توکن در حافظهٔ برنامه می‌ماند و ذخیره نمی‌شود.',
                  style: TextStyle(color: Colors.white70),
                ),
              ],
            ),
          ),
          _card(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text('صرافی‌های من',
                    style: TextStyle(fontSize: 20, fontWeight: FontWeight.bold)),
                const SizedBox(height: 8),
                const Text(
                  'اتصال دستی فقط برای خواندن موجودی است؛ ارسال سفارش و معاملات خودکار خاموش است. '
                  'کلید بدون مجوز معامله/برداشت بسازید.',
                ),
                const SizedBox(height: 12),
                for (final exchange in _supportedExchanges)
                  Card(
                    child: ExpansionTile(
                      leading: const Icon(Icons.account_balance, color: Color(0xff54d6a0)),
                      title: Text(exchange['name']!),
                      subtitle: Text(_connectionSummary(exchange['id']!)),
                      children: [
                        for (final market in exchange['markets'] as List<String>)
                          ...[
                            ListTile(
                              title: Text(
                                  market == 'spot' ? 'Spot' : 'USDT Perpetual (Swap)'),
                              subtitle: _balances['${exchange['id']}:$market'] == null
                                  ? null
                                  : Text(_balances['${exchange['id']}:$market']!),
                              trailing: _isConnected(exchange['id']!, market)
                                  ? Wrap(
                                      crossAxisAlignment: WrapCrossAlignment.center,
                                      children: [
                                        IconButton(
                                          tooltip: 'به‌روزرسانی موجودی',
                                          onPressed: () =>
                                              _loadBalance(exchange['id']!, market),
                                          icon: const Icon(Icons.refresh),
                                        ),
                                        TextButton(
                                          onPressed: () => _disconnectExchange(
                                              exchange['id']!, market),
                                          child: const Text('قطع اتصال'),
                                        ),
                                      ],
                                    )
                                  : OutlinedButton(
                                      onPressed: () => _connectExchange(
                                          exchange['id']!, market),
                                      child: const Text('اتصال فقط‌خواندنی'),
                                    ),
                            ),
                            if (market == 'spot' &&
                                !(exchange['markets'] as List<String>)
                                    .contains('swap'))
                              const ListTile(
                                title: Text('USDT Perpetual (Swap)'),
                                subtitle: Text(
                                    'اتصال موجودی فیوچرز برای این صرافی در این نسخه پشتیبانی نمی‌شود.'),
                                enabled: false,
                              ),
                          ],
                      ],
                    ),
                  ),
                Card(
                  child: ListTile(
                    leading: const Icon(Icons.block, color: Colors.amber),
                    title: const Text('BTCC'),
                    subtitle: const Text('آداپتر API تأییدشده در دسترس نیست؛ اتصال غیرفعال است.'),
                  ),
                ),
                OutlinedButton.icon(
                  onPressed: _tokenController.text.trim().isEmpty ? null : _loadConnections,
                  icon: const Icon(Icons.refresh),
                  label: const Text('بارگذاری اتصال‌های ذخیره‌شده'),
                ),
              ],
            ),
          ),
          _card(
            child: ListTile(
              contentPadding: EdgeInsets.zero,
              leading: Icon(
                _aiConfigured ? Icons.check_circle : Icons.info_outline,
                color: _aiConfigured ? const Color(0xff54d6a0) : Colors.amber,
              ),
              title: const Text('هوش مصنوعی Gemini'),
              subtitle: Text(
                _aiConfigured
                    ? 'کلید در سرویس تنظیم شده؛ سه تحلیل‌گر و مدیر اجماع فعال‌اند.'
                    : 'کلید GEMINI_API_KEY را در فایل محیطی خصوصی VPS تنظیم کنید؛ '
                        'کلید را در برنامه یا GitHub قرار ندهید.',
              ),
            ),
          ),
          _card(
            child: const ListTile(
              contentPadding: EdgeInsets.zero,
              leading: Icon(Icons.lock_outline, color: Color(0xff54d6a0)),
              title: Text('حالت معامله'),
              subtitle: Text(
                'فقط تحلیل و مشاهدهٔ موجودی. سفارش واقعی و Paper Trading پایدار '
                'در این نسخه فعال نیستند.',
              ),
            ),
          ),
        ],
      );

  Widget _chatView() => Column(
        children: [
          Expanded(
            child: ListView.builder(
              padding: const EdgeInsets.all(16),
              itemCount: _messages.length,
              itemBuilder: (context, index) {
                final message = _messages[index];
                final isUser = message['role'] == 'user';
                return Align(
                  alignment: isUser ? Alignment.centerRight : Alignment.centerLeft,
                  child: Card(
                    color: isUser
                        ? const Color(0xff193b39)
                        : const Color(0xff151a2e),
                    child: Padding(
                      padding: const EdgeInsets.all(14),
                      child: ConstrainedBox(
                        constraints: const BoxConstraints(maxWidth: 640),
                        child: Text(message['text']!),
                      ),
                    ),
                  ),
                );
              },
            ),
          ),
          if (_chatLoading) const LinearProgressIndicator(),
          Padding(
            padding: const EdgeInsets.all(12),
            child: Row(
              children: [
                Expanded(
                  child: TextField(
                    controller: _chatController,
                    onSubmitted: (_) => _sendChat(),
                    decoration: const InputDecoration(
                      hintText: 'پیام خود را بنویسید',
                      border: OutlineInputBorder(),
                    ),
                  ),
                ),
                const SizedBox(width: 8),
                FilledButton(
                  onPressed: _chatLoading ? null : _sendChat,
                  child: const Text('ارسال'),
                ),
              ],
            ),
          ),
        ],
      );

  bool _isConnected(String exchange, String marketType) =>
      _connections.any(
        (connection) =>
            connection['exchange'] == exchange &&
            connection['market_type'] == marketType,
      );

  String _connectionSummary(String exchange) {
    final markets = _connections
        .where((connection) => connection['exchange'] == exchange)
        .map((connection) => connection['market_type'] as String)
        .toList();
    return markets.isEmpty ? 'متصل نیست' : 'فقط‌خواندنی: ${markets.join('، ')}';
  }

  Widget _card({required Widget child}) => Card(
        margin: const EdgeInsets.only(bottom: 16),
        child: Padding(padding: const EdgeInsets.all(18), child: child),
      );

  Widget _dropdown(
    String label,
    String value,
    List<String> options,
    ValueChanged<String> onChanged,
  ) =>
      DropdownButton<String>(
        value: value,
        onChanged: (next) {
          if (next != null) onChanged(next);
        },
        items: [
          for (final option in options)
            DropdownMenuItem(value: option, child: Text('$label: $option')),
        ],
      );

  Widget _indicatorRow(String name, dynamic value) => Padding(
        padding: const EdgeInsets.symmetric(vertical: 3),
        child: Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            Text(name, style: const TextStyle(color: Colors.white70)),
            Text((value as num).toStringAsFixed(4)),
          ],
        ),
      );
}

class CandleChartPainter extends CustomPainter {
  CandleChartPainter(this.candles);

  final List<Map<String, dynamic>> candles;

  @override
  void paint(Canvas canvas, Size size) {
    if (candles.isEmpty) return;
    final lows = candles.map((item) => (item['low'] as num).toDouble()).toList();
    final highs = candles.map((item) => (item['high'] as num).toDouble()).toList();
    final minPrice = lows.reduce((a, b) => a < b ? a : b);
    final maxPrice = highs.reduce((a, b) => a > b ? a : b);
    final span = (maxPrice - minPrice).abs();
    final range = span == 0 ? 1.0 : span;
    final step = size.width / candles.length;
    final candleWidth = (step * 0.62).clamp(1.0, 12.0).toDouble();
    final grid = Paint()
      ..color = const Color(0x14ffffff)
      ..strokeWidth = 1;
    for (var index = 1; index < 4; index++) {
      final y = size.height * index / 4;
      canvas.drawLine(Offset(0, y), Offset(size.width, y), grid);
    }
    for (var index = 0; index < candles.length; index++) {
      final candle = candles[index];
      final open = (candle['open'] as num).toDouble();
      final close = (candle['close'] as num).toDouble();
      final high = (candle['high'] as num).toDouble();
      final low = (candle['low'] as num).toDouble();
      final x = step * (index + 0.5);
      final y = (price) => size.height - ((price - minPrice) / range * size.height);
      final color = close >= open ? const Color(0xff54d6a0) : const Color(0xffff7787);
      final paint = Paint()
        ..color = color
        ..strokeWidth = 1.2;
      canvas.drawLine(Offset(x, y(high)), Offset(x, y(low)), paint);
      final top = y(open < close ? close : open);
      final bottom = y(open < close ? open : close);
      canvas.drawRect(
        Rect.fromLTRB(x - candleWidth / 2, top, x + candleWidth / 2,
            bottom == top ? bottom + 1 : bottom),
        paint,
      );
    }
  }

  @override
  bool shouldRepaint(covariant CandleChartPainter oldDelegate) =>
      oldDelegate.candles != candles;
}
