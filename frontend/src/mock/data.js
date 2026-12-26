export const MOCK_STATS = {
  totalShipments: 1250,
  failedDeliveries: 156,
  rescuedShipments: 84,
  pendingResponses: 32,
  rescueRate: '53.8%',
  rtoRate: '5.8%',
};

export const MOCK_SHIPMENTS = [
  {
    id: 'AWB123456789',
    customerName: 'Rahul Sharma',
    phone: '987XXXXX21',
    failureReason: 'Address incomplete',
    language: 'Hindi',
    status: 'Pending Rescue',
    date: '2026-12-25 14:30',
  },
  {
    id: 'AWB987654321',
    customerName: 'Priya Singh',
    phone: '912XXXXX45',
    failureReason: 'Customer unavailable',
    language: 'English',
    status: 'Rescued',
    date: '2026-12-25 12:15',
  },
  {
    id: 'AWB556677889',
    customerName: 'Amit Kumar',
    phone: '880XXXXX12',
    failureReason: 'Refused by customer',
    language: 'Bengali',
    status: 'Failed',
    date: '2026-12-24 16:45',
  },
  {
    id: 'AWB112233445',
    customerName: 'Sneha Patel',
    phone: '776XXXXX90',
    failureReason: 'Wrong phone number',
    language: 'Gujarati',
    status: 'Active Conversation',
    date: '2026-12-25 09:00',
  },
];

export const MOCK_CONVERSATIONS = [
  {
    id: 'C1',
    shipmentId: 'AWB123456789',
    customerName: 'Rahul Sharma',
    lastMessage: 'I will be available tomorrow after 5 PM.',
    timestamp: '10:30 AM',
    status: 'Pending',
    messages: [
      { sender: 'AI', text: 'Hi Rahul, we tried delivering your package but noticed the address might be incomplete. Could you please confirm your full address?', time: '09:00 AM' },
      { sender: 'Customer', text: 'Oh, sorry. It is House No 42, Sector 15, Gurgaon.', time: '09:15 AM' },
      { sender: 'AI', text: 'Thank you! When would be the best time to re-attempt delivery?', time: '09:20 AM' },
      { sender: 'Customer', text: 'I will be available tomorrow after 5 PM.', time: '10:30 AM' },
    ]
  },
  {
    id: 'C2',
    shipmentId: 'AWB112233445',
    customerName: 'Sneha Patel',
    lastMessage: 'Please call before coming.',
    timestamp: 'Yesterday',
    status: 'Human Takeover',
    messages: [
      { sender: 'AI', text: 'Hi Sneha, our delivery partner couldn\'t reach you. Is there a better number or time?', time: 'Yesterday' },
      { sender: 'Customer', text: 'Please call before coming.', time: 'Yesterday' },
    ]
  }
];

export const MOCK_ANALYTICS = {
  ndrTrends: [
    { label: 'Mon', value: 45 },
    { label: 'Tue', value: 52 },
    { label: 'Wed', value: 38 },
    { label: 'Thu', value: 65 },
    { label: 'Fri', value: 48 },
    { label: 'Sat', value: 30 },
    { label: 'Sun', value: 25 },
  ],
  languageStats: [
    { label: 'Hindi', value: 45 },
    { label: 'English', value: 30 },
    { label: 'Tamil', value: 10 },
    { label: 'Bengali', value: 8 },
    { label: 'Others', value: 7 },
  ]
};
