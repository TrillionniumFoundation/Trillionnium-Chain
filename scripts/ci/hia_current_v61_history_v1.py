#!/usr/bin/env python3
"""Read the immutable V61 authority from its genuine finite Git source view.

The current V48 execution source remains current. Only its separately retained
historical data alias is used by the unchanged V61 -> V60 -> V58 validators.
This is source admission, never metadata or native execution qualification.
"""
from __future__ import annotations

from pathlib import Path
import hashlib
import stat
import tempfile

import hia_exact_ci_graph_v61 as predecessor

ROOT = Path(__file__).resolve().parents[2]
HISTORICAL_HEAD = '56eb81595334cead1980e5efc7a1370cd2175728'
HISTORICAL_TREE = '1f4d01978d61d4f7d442bcbb8dd5e57d4aea6ab6'
ALIASES = {'scripts/ci/hia_current_execution_scope_v48.py': '.github/workflow-history/current-cargo-v62/scripts/ci/hia_current_execution_scope_v48.py', 'scripts/ci/join_generation_current_consumers_v48.py': '.github/workflow-history/current-cargo-v62/scripts/ci/join_generation_current_consumers_v48.py'}
SOURCES = {'.github/workflows/hia-current-cargo-graph-v58.yml': {'bytes': 5119,
                                                       'git_blob': '19ede1a4df5f7cd4f0130b15f2894c038559a98f',
                                                       'mode': '100644',
                                                       'sha256': 'a6d056db47bd822ab566d617f5076f25c88194501a6ff95c874aef98189451f1'},
 '.github/workflows/hia-current-cargo-graph-v60.yml': {'bytes': 6626,
                                                       'git_blob': '6155a813bf627f8b1b21531909a5dfd78d0d23d8',
                                                       'mode': '100644',
                                                       'sha256': 'd9346a3b56d638240720b44daec5238b2183fa790d62220ccc90af56e54afdfd'},
 'config/pon/hia-current-cargo-graph-v49.json': {'bytes': 52424,
                                                 'git_blob': '38c5f7c99e730ac2571dd2bff69c09a0da8558a4',
                                                 'mode': '100644',
                                                 'sha256': 'fa6228b5a54eb07d080c44f8ea7e6a731b297d007bfcdf216f652cb020bcb151'},
 'config/pon/hia-current-cargo-graph-v50.json': {'bytes': 78902,
                                                 'git_blob': 'e7d40b1e3b9e364ddf8b2850055aeb8d530efc7f',
                                                 'mode': '100644',
                                                 'sha256': '01841e5a943925fe92a70309176a53388378dd07e04e4a24d5b0490b94d95b89'},
 'config/pon/hia-current-cargo-graph-v51.json': {'bytes': 158094,
                                                 'git_blob': '164f9a37620086aed0c84d8d9a1caa5a729c182d',
                                                 'mode': '100644',
                                                 'sha256': 'e476c2bdebdcbb60b415bc67122ce4da504da4dc2422f4f9168076785f4403a2'},
 'config/pon/hia-current-cargo-graph-v52.json': {'bytes': 154237,
                                                 'git_blob': '61b9856944466ea16a88d5a13a0ab31a5be1a064',
                                                 'mode': '100644',
                                                 'sha256': 'e1f300fe65fda5ce3a2084791790fd1f9b07e478d290d9164b8463770bda50f1'},
 'config/pon/hia-current-cargo-graph-v53.json': {'bytes': 154094,
                                                 'git_blob': '925400fef58b27d2fe0ff3671deb5eca283c4139',
                                                 'mode': '100644',
                                                 'sha256': '418bec33f79bbb4a66c8084c6bbc2daba2f957038c9ce46602ac786d70156281'},
 'config/pon/hia-current-cargo-graph-v54.json': {'bytes': 154098,
                                                 'git_blob': '520d8071d780b33112b46a408b97e1fcc21ccb62',
                                                 'mode': '100644',
                                                 'sha256': '7c03bf7ed303c774e6ff0991de90e205ed0729f97f9b23e0fb9ab1250885e2ac'},
 'config/pon/hia-current-cargo-graph-v55.json': {'bytes': 154128,
                                                 'git_blob': '8e7c7a47d4156f07a3ccc4c5b22bbefec08e86e0',
                                                 'mode': '100644',
                                                 'sha256': '59599fe9586697d1d432cc052af2fd061fb97a08ae317ac27ba3ae02b53ed4e0'},
 'config/pon/hia-current-cargo-graph-v56.json': {'bytes': 154127,
                                                 'git_blob': '6fb8c4052c863485b9560874fa7dde3f793a3c9d',
                                                 'mode': '100644',
                                                 'sha256': 'f84c710588adc31ac3e454c3e7ed95ed4a257a7aa672fec6b5a10a82c43eaf1f'},
 'config/pon/hia-current-cargo-graph-v58.json': {'bytes': 434574,
                                                 'git_blob': 'ea1efc86faad633c4ab441fbc0372624c1c08dad',
                                                 'mode': '100644',
                                                 'sha256': 'a076e3ada4175edc6d6f8ef5d4e51b5b247b257f2c8e8aad115349e88f776b8c'},
 'config/pon/hia-current-cargo-graph-v60.json': {'bytes': 470911,
                                                 'git_blob': '9764749840fd075fda98865469ee79e947c66d0e',
                                                 'mode': '100644',
                                                 'sha256': '5143fe18a081d334d6976e28290deb8b65f2102f0f6257e03768cdcc43fa150d'},
 'config/pon/hia-current-cargo-graph-v61.json': {'bytes': 497258,
                                                 'git_blob': 'c1cb856b49a0c8f2ffc8f9e32ef09f8de497ab18',
                                                 'mode': '100644',
                                                 'sha256': '4c47f739a785aa958b0712474666390217b2675ead29ff06d0d5a1db5a4883d5'},
 'hia/qualification/current-cargo-graph-v49/historical-workflow.yml': {'bytes': 4855,
                                                                       'git_blob': 'dcd8887498d904a71a93f0afed5c7839365c54b2',
                                                                       'mode': '100644',
                                                                       'sha256': '05452ae418b1a9facd15ac484cd99c905e242bbff8e0d5f71c93df0357189e8c'},
 'hia/qualification/current-cargo-graph-v49/normalized-graphs.json.gz': {'bytes': 279605,
                                                                         'git_blob': '99cdcc868c658e5bff8ba9832ef44e62c4b9ae2b',
                                                                         'mode': '100644',
                                                                         'sha256': '6f7755bf9879d285ea389349938cf648c17857d6071401f425db25e5402bfbbb'},
 'hia/qualification/current-cargo-graph-v50/historical-workflow.yml': {'bytes': 5437,
                                                                       'git_blob': 'f55bbd890348951e9ad37200d6bb2eba8603ef2f',
                                                                       'mode': '100644',
                                                                       'sha256': '998eee7531d0d070b535dfc251597748795f8cbf6480e3c727abcdba7a03c0f6'},
 'hia/qualification/current-cargo-graph-v50/normalized-graphs.json.gz': {'bytes': 280282,
                                                                         'git_blob': 'b6b196bb8ad024859d762a2267d7b0081c8063ba',
                                                                         'mode': '100644',
                                                                         'sha256': 'f15cba98281306af74b2eecde180ed4a98cf74396889e245705cdb61eb539eb8'},
 'hia/qualification/current-cargo-graph-v50/observation.json': {'bytes': 220614,
                                                                'git_blob': 'eddb5c9027c7c45298fc51a4416b3afb23c0a5ed',
                                                                'mode': '100644',
                                                                'sha256': '201d86d9eaa8d78912bf0588d1943ca4aee8af21d0d0c8c925db24a48add0de5'},
 'hia/qualification/current-cargo-graph-v51/historical-workflow.yml': {'bytes': 5966,
                                                                       'git_blob': '0ffb67ceca6ac5cc01f4c02207960387b235060e',
                                                                       'mode': '100644',
                                                                       'sha256': '1f9a3056c2009e302befd178b3c3ef79d980d2c0a52a9b1c036a13f9215f34da'},
 'hia/qualification/current-cargo-graph-v51/normalized-graphs.json.gz': {'bytes': 521268,
                                                                         'git_blob': '3d1f882962ba7c4372cdcabcc8ea1bbf3a0238f1',
                                                                         'mode': '100644',
                                                                         'sha256': 'f0e206c96c1c695d1bfddef722773b57bb086f7d1f9bbe288e3f317d5c64fbc1'},
 'hia/qualification/current-cargo-graph-v51/observation.json': {'bytes': 187496,
                                                                'git_blob': '9a57fdabd1ccc5d8a2bbe398638de80c15a3ffd9',
                                                                'mode': '100644',
                                                                'sha256': '38c39ae4ff0d3f2badbcafbea1f6c3899f94aa288d6bdadb0b6cd39ddb7cb35c'},
 'hia/qualification/current-cargo-graph-v52/historical-workflow.yml': {'bytes': 6278,
                                                                       'git_blob': 'a3f2a12440bb0b3cf031e523c217e52148884176',
                                                                       'mode': '100644',
                                                                       'sha256': '72c96d5f0f2348a0f17df5cb9f8e4fa6fb352b8c1f03b7fc22aea57ea4d08854'},
 'hia/qualification/current-cargo-graph-v52/normalized-graphs.json.gz': {'bytes': 521558,
                                                                         'git_blob': '9c97c0fbb196a337eb8df1eecec0318f599dfa06',
                                                                         'mode': '100644',
                                                                         'sha256': '450a04837e448785639e1cc0a1b349f1678155ec1b1c752dbc6ddc86ada18d29'},
 'hia/qualification/current-cargo-graph-v52/observation.json': {'bytes': 197981,
                                                                'git_blob': '4047685c0ac7e96fa85ef0132d6e963c8f4078c0',
                                                                'mode': '100644',
                                                                'sha256': '1b1e47d8cd8ec455dbf90c39374a675bc4680a319bee0422ffd5115821adc253'},
 'hia/qualification/current-cargo-graph-v53/historical-workflow.yml': {'bytes': 6590,
                                                                       'git_blob': 'b6c99d560e140887a8ecce6028e60a08832c5ea8',
                                                                       'mode': '100644',
                                                                       'sha256': '4b9498723220451519eb52fba9fec94ea08ba43aa8adb682571708f8aa2b76ed'},
 'hia/qualification/current-cargo-graph-v53/normalized-graphs.json.gz': {'bytes': 521753,
                                                                         'git_blob': '01b855cbfd169933e3f2cdd4fca380c725d8c251',
                                                                         'mode': '100644',
                                                                         'sha256': 'dc89e4e6f076b33485bf5dbe21fa00ea06cf7994f7d51570090d26abadef4c60'},
 'hia/qualification/current-cargo-graph-v53/observation.json': {'bytes': 208258,
                                                                'git_blob': '14a0108ac6a9675280d0071e4033635f8030b088',
                                                                'mode': '100644',
                                                                'sha256': '5ad0c51443446621ebb3f63fab83d30888ba0b4c1a47b2c30b43f7ee5c07d169'},
 'hia/qualification/current-cargo-graph-v54/historical-workflow.yml': {'bytes': 6902,
                                                                       'git_blob': '473f03d1d898ef12f1da168fc94937083fbca213',
                                                                       'mode': '100644',
                                                                       'sha256': '01e8bf5951dc4068ae73f5f5770741c7dfe76e8bf8c3eb7e89f571107b2f4289'},
 'hia/qualification/current-cargo-graph-v54/normalized-graphs.json.gz': {'bytes': 521753,
                                                                         'git_blob': '01b855cbfd169933e3f2cdd4fca380c725d8c251',
                                                                         'mode': '100644',
                                                                         'sha256': 'dc89e4e6f076b33485bf5dbe21fa00ea06cf7994f7d51570090d26abadef4c60'},
 'hia/qualification/current-cargo-graph-v54/observation.json': {'bytes': 209758,
                                                                'git_blob': 'c303afd4c1711a1dceb2d501dd8a1b7fafb8b483',
                                                                'mode': '100644',
                                                                'sha256': 'ae2c3d35c6a9cbefc0d7cdf2224c32a20be8b86a9b4f8cbc12383cc16e105d1c'},
 'hia/qualification/current-cargo-graph-v55/historical-workflow.yml': {'bytes': 7214,
                                                                       'git_blob': 'f1ad132f7e8c15b1b7831102f4c51609a83f3dcc',
                                                                       'mode': '100644',
                                                                       'sha256': '78887c6fc443f4acd3aedf0a73633ce25a4bc17a62d988cc59772e2f829d9cae'},
 'hia/qualification/current-cargo-graph-v55/normalized-graphs.json.gz': {'bytes': 521753,
                                                                         'git_blob': '01b855cbfd169933e3f2cdd4fca380c725d8c251',
                                                                         'mode': '100644',
                                                                         'sha256': 'dc89e4e6f076b33485bf5dbe21fa00ea06cf7994f7d51570090d26abadef4c60'},
 'hia/qualification/current-cargo-graph-v55/observation.json': {'bytes': 155565,
                                                                'git_blob': '8dd39fcb88d3bffb689078a2e6b442abf83f4397',
                                                                'mode': '100644',
                                                                'sha256': 'c121b122c2a3cc004a3e92690f8883b940768fd5b297b4efcb2e18411ad06c9b'},
 'hia/qualification/current-cargo-graph-v56/historical-workflow.yml': {'bytes': 7526,
                                                                       'git_blob': '6756e3653fab6812d8a0b9aaee07c3aea826935b',
                                                                       'mode': '100644',
                                                                       'sha256': 'c4726ff7802e4b90f2b4d24efb133b64d486c067dea6d606d057b307d361f979'},
 'hia/qualification/current-cargo-graph-v56/normalized-graphs.json.gz': {'bytes': 521753,
                                                                         'git_blob': '01b855cbfd169933e3f2cdd4fca380c725d8c251',
                                                                         'mode': '100644',
                                                                         'sha256': 'dc89e4e6f076b33485bf5dbe21fa00ea06cf7994f7d51570090d26abadef4c60'},
 'hia/qualification/current-cargo-graph-v56/observation.json': {'bytes': 155564,
                                                                'git_blob': '57cdadaa67c51a47d54e0cb0dad28993f96f9f74',
                                                                'mode': '100644',
                                                                'sha256': '11d061dc71d695fa48e3d4e49a64e8f1325461ded7b9d99f5340660f4edd7f67'},
 'hia/qualification/current-cargo-graph-v57-bpro-inert-20261224/observation.json': {'bytes': 155547,
                                                                                    'git_blob': '70e7be04875ee97b63d6d598c1a527defe77bca1',
                                                                                    'mode': '100644',
                                                                                    'sha256': '2037fb6ae6e655555446b94bb3dabf32e4c397dd078762666b38debb73a86fe1'},
 'hia/qualification/current-cargo-graph-v58/normalized-graphs.json.gz': {'bytes': 522473,
                                                                         'git_blob': '69da575437879948dea0c292eaff994136d03a48',
                                                                         'mode': '100644',
                                                                         'sha256': '523205e4fa1e17bf9ab62832eebdbf4a4a351bb2c247a5a196adef1b9aea317b'},
 'hia/qualification/current-cargo-graph-v60/README.md': {'bytes': 10893,
                                                         'git_blob': '94765a2af37143bac2035c444079282ef0f12620',
                                                         'mode': '100644',
                                                         'sha256': '55bd661e25d06cfda098d1082224d34eae11c430512fe80f751ae674d3a3b189'},
 'hia/qualification/current-cargo-graph-v60/historical-v58-dispatcher.yml': {'bytes': 3912,
                                                                             'git_blob': 'f2330b636e170665e4326c453d89c98cd8560371',
                                                                             'mode': '100644',
                                                                             'sha256': '7a3eeb6084b69da7ee5fd5e98c46e45b9d4557ed83cb07e28ff526ed8eddb1da'},
 'hia/qualification/current-cargo-graph-v60/normalized-graphs.json.gz': {'bytes': 522590,
                                                                         'git_blob': 'da5c326010f8f94089acff2a24ce740b416c5c2c',
                                                                         'mode': '100644',
                                                                         'sha256': '4337fda36ee76d11473dd44b6183d168e48922ea3981e4ff7d7744885bc8cbbb'},
 'hia/qualification/current-cargo-graph-v61/historical-v60-dispatcher.yml': {'bytes': 4515,
                                                                             'git_blob': 'b6ab9cd14f72a6e062302a26924ffcb371d1eeb5',
                                                                             'mode': '100644',
                                                                             'sha256': 'd7f7302144ed2bba083dc8534cfb51efdb25fe38b92475e7e3c3ddeddcc38722'},
 'hia/qualification/current-cargo-graph-v61/normalized-graphs.json.gz': {'bytes': 522696,
                                                                         'git_blob': 'e35b56a359e46b5c97239a2563c1776a52b13af6',
                                                                         'mode': '100644',
                                                                         'sha256': '6584deaf4db697feeb0d95fa46b7a068be1ab525e4ecbac4d53461ed02bf2abd'},
 'scripts/ci/hia_current_execution_scope_v48.json': {'bytes': 32614,
                                                     'git_blob': 'd5c2c8d84ffb89b0315b8dc6ddacc74d25bc6ad6',
                                                     'mode': '100644',
                                                     'sha256': '8b1d8c5ad16e496daecba1289eb369678a6648e04c69b6597ad977edcf437509'},
 'scripts/ci/hia_current_execution_scope_v48.py': {'bytes': 19874,
                                                   'git_blob': '1775a391a5ece6f9935feeeea7d4263a8c95fb49',
                                                   'mode': '100644',
                                                   'sha256': '3622b0996c5bb256e2b5c8864ba3d1ec413ee8411d06701fd3d93aaf914e3396'},
 'scripts/ci/hia_exact_ci_graph_v42.py': {'bytes': 15217,
                                          'git_blob': '115c764b93c346cc763ce044926610fbedf3edd5',
                                          'mode': '100644',
                                          'sha256': '0580067ab340239309ea42b10cf0cb8433bdce6c7f79280c79223b532213396c'},
 'scripts/ci/hia_exact_ci_graph_v49.py': {'bytes': 21476,
                                          'git_blob': '471eb2c30e049734f6b1460a197a689e036a0fe2',
                                          'mode': '100644',
                                          'sha256': 'bb8730be6bf5e0be07abf1970cba246d09704e268c85a3f7d0e4fa52b24ba839'},
 'scripts/ci/hia_exact_ci_graph_v50.py': {'bytes': 13601,
                                          'git_blob': 'ce7aa59d102550212fd2bc90d0c8f594baf5c6db',
                                          'mode': '100644',
                                          'sha256': 'f0b7b28ba11206d4cd7a6d4e2f21a6f62f023ea854417d9686d81193994999a1'},
 'scripts/ci/hia_exact_ci_graph_v51.py': {'bytes': 21560,
                                          'git_blob': 'be10d2a19e785e19c48f7c1e1a4a1c775c92a9b9',
                                          'mode': '100644',
                                          'sha256': '234979f80bf67d611aa73ecb47b31ed5ca920810a7860d006fbb6e13dcd78a9e'},
 'scripts/ci/hia_exact_ci_graph_v52.py': {'bytes': 16249,
                                          'git_blob': 'c211ac88eeed0056729e617d93640e31c591c020',
                                          'mode': '100644',
                                          'sha256': '4e15cec8d5c3cd9cd0659e9d98a67ae48e35130ab1e9c8e9068fcb49c5ce2c44'},
 'scripts/ci/hia_exact_ci_graph_v53.py': {'bytes': 14115,
                                          'git_blob': '2177816284a8babb682df2aeb40e1f16903e0856',
                                          'mode': '100644',
                                          'sha256': '95008c9548627f613472465bf2f020cf8d3e335cdb68a521f72c422e399d9408'},
 'scripts/ci/hia_exact_ci_graph_v54.py': {'bytes': 14123,
                                          'git_blob': 'a07c063ac3c631990220d5068d2470b0e3236938',
                                          'mode': '100644',
                                          'sha256': '54672d32fdbe8c02a3a18006046dc30c91c0a136943d18d8bb34f0646b9d813a'},
 'scripts/ci/hia_exact_ci_graph_v55.py': {'bytes': 14157,
                                          'git_blob': 'aff9c952376dc6d9ef2fb0d630e78e74c60bf5ce',
                                          'mode': '100644',
                                          'sha256': '3a2408bdb0bb38a31ff84c9fdaf38e25b5191f390b1c793d0a4bea5fec3fe587'},
 'scripts/ci/hia_exact_ci_graph_v56.py': {'bytes': 14160,
                                          'git_blob': '90d8a3a09d58c1aa4792c065a4440f9ea5dd24b5',
                                          'mode': '100644',
                                          'sha256': 'eda40fcf92cda810fdc84fea4f5cd1bfee06dcc24a07895667f72579afe0651a'},
 'scripts/ci/hia_exact_ci_graph_v58.py': {'bytes': 43247,
                                          'git_blob': 'c16f904de584ce0702cddf131469a565e90f7b1e',
                                          'mode': '100644',
                                          'sha256': '4e3c0876ff2500654ce4da77c02729e4c58e5558541f3118cbb36b3e0a622d9f'},
 'scripts/ci/hia_exact_ci_graph_v60.py': {'bytes': 30799,
                                          'git_blob': '7b70be9151e2007dcbed2407cc6889f14e10a0d4',
                                          'mode': '100644',
                                          'sha256': 'dd8bae7de7ad010bc2ec0a4a8173a12f1c47c1e06cb6c8f62e3026a72af62d09'},
 'scripts/ci/hia_exact_ci_inputs_v42.py': {'bytes': 27909,
                                           'git_blob': 'c1730bf4723b083a69260ee3dcc4f77a154ceab5',
                                           'mode': '100644',
                                           'sha256': 'ac111b8b2dfd282d0abb517af51ff3715f3acf8d19201c68805cb9952eb94415'},
 'scripts/ci/join_generation_current_consumers_v48.py': {'bytes': 49112,
                                                         'git_blob': '803f7ab38d630b6130ad52c7c5bbe9f555772ae3',
                                                         'mode': '100644',
                                                         'sha256': '247f278a4af9c282e7deaa2dc43330f7591575dd0d1568752f251503e6ec7e9c'},
 'scripts/ci/test_hia_exact_ci_graph_v42.py': {'bytes': 27444,
                                               'git_blob': '8724debf3971f271d4405353ca66a8860acec9e0',
                                               'mode': '100644',
                                               'sha256': 'c0aaed6aa8a3549c88089e55be3f4b8ef075ab0119e1f92a2abd887d9f5265b0'},
 'scripts/ci/test_hia_exact_ci_graph_v49.py': {'bytes': 5387,
                                               'git_blob': '58e9288dc6981b6df2b73bfc35aae0a13278b3b4',
                                               'mode': '100644',
                                               'sha256': 'cf4f879f12481ae054231bee1df4c9fc603321c18885d382b0371770eb73ed08'},
 'scripts/ci/test_hia_exact_ci_graph_v50.py': {'bytes': 7826,
                                               'git_blob': 'b7de59136737a255ff2db77faa8ad97923a853fe',
                                               'mode': '100644',
                                               'sha256': '2f266fd365a950de9036c5859d5caddd43c58f239f34dd6a7e64ed3db6fb5f0e'},
 'scripts/ci/test_hia_exact_ci_graph_v51.py': {'bytes': 9022,
                                               'git_blob': '43b3628d25b5ece639a2166bd09d3c8a3d917700',
                                               'mode': '100644',
                                               'sha256': 'b41a6c9cda32ed05e47bea67f08eb451e087154c45f8f4d9a1d36ed518297b8d'},
 'scripts/ci/test_hia_exact_ci_graph_v52.py': {'bytes': 11064,
                                               'git_blob': 'fb63552c60eba86cc124fca4d8150de7b31174d1',
                                               'mode': '100644',
                                               'sha256': '10f07453c379dcfdeee52273fbae123250f5e6b90196bb78ddc3f5d93016f4d9'},
 'scripts/ci/test_hia_exact_ci_graph_v53.py': {'bytes': 10778,
                                               'git_blob': '5bf97d3fa76384cb145c2584fb8bdb2553f4b775',
                                               'mode': '100644',
                                               'sha256': '51099d3e3c1f37e22670cee38e0860c896825b5b6bcb82c45c55248c02a2344b'},
 'scripts/ci/test_hia_exact_ci_graph_v54.py': {'bytes': 10782,
                                               'git_blob': '4ed1e5629838ca77e4e43715e16c5d92fd1c4b9e',
                                               'mode': '100644',
                                               'sha256': '12b61e0dfb483c0682a8d6ba1406fda172374faa138dfa69717ddebf4f1194bc'},
 'scripts/ci/test_hia_exact_ci_graph_v55.py': {'bytes': 11090,
                                               'git_blob': 'a515620e226740225860d47681ee4319e945cf1b',
                                               'mode': '100644',
                                               'sha256': '2588e76036e78d3183f00ddc96bb7abef9f560ff5b7fe8bfaf4a118b4ee0ca5f'},
 'scripts/ci/test_hia_exact_ci_graph_v56.py': {'bytes': 11198,
                                               'git_blob': '3f0662108469d39b11299400cc59076c22cacdcf',
                                               'mode': '100644',
                                               'sha256': '719405ae610e4f3a7f7643e5b7231069b9348cf9290088afb08d60c347a6245e'},
 'scripts/ci/test_hia_exact_ci_graph_v58.py': {'bytes': 33744,
                                               'git_blob': '896064cb0cda2933f10ff7d46f29c9c90dedeaa8',
                                               'mode': '100644',
                                               'sha256': '4bd309c3866f2ba3aa7df79d3fc38767fe60c06ea4e53315c86b29665d1bb784'},
 'scripts/ci/test_hia_exact_ci_graph_v60.py': {'bytes': 32630,
                                               'git_blob': '9727465f6b910501189f518e313e6f41730daa59',
                                               'mode': '100644',
                                               'sha256': '37697b8adddda579a8c81a5feab19a328cca8f34b397738cf883530c8d6b70d9'}}

SOURCE_ROSTER_SHA256 = '2fb2870667dfd348bdbce18caba69bd9dd472305cf9f08d797c1c60cff604699'

def require(condition, message):
    if not condition:
        raise ValueError("V61 historical custody: " + message)

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw,
                                    usedforsecurity=False).hexdigest()}

def snapshot(root):
    root = Path(root).resolve(strict=True)
    require(Path(__file__).resolve(strict=True) ==
            root / "scripts/ci/hia_current_v61_history_v1.py",
            "historical reader belongs to another checkout")
    require(ALIASES == {'scripts/ci/hia_current_execution_scope_v48.py': '.github/workflow-history/current-cargo-v62/scripts/ci/hia_current_execution_scope_v48.py', 'scripts/ci/join_generation_current_consumers_v48.py': '.github/workflow-history/current-cargo-v62/scripts/ci/join_generation_current_consumers_v48.py'},
        "unreviewed historical alias roster")
    require(predecessor.git(root, "rev-parse", HISTORICAL_HEAD + "^{tree}") == HISTORICAL_TREE,
            "genuine historical tree differs")
    require(hashlib.sha256(("\n".join(sorted(SOURCES)) + "\n").encode()).hexdigest() == SOURCE_ROSTER_SHA256,
            "historical source roster changed")
    entries = {}
    for row in predecessor.git(root, "ls-tree", "-rz", HISTORICAL_HEAD,
                               "--", *sorted(SOURCES), raw=True).split(b"\0"):
        if row:
            header, name = row.split(b"\t", 1)
            entries[name.decode()] = tuple(header.decode().split())
    require(set(entries) == set(SOURCES), "historical source roster is incomplete")
    observed, payloads = {}, {}
    for name, expected in SOURCES.items():
        require(entries[name] == (expected["mode"], "blob", expected["git_blob"]),
                "historical Git blob or mode changed: " + name)
        materialized = ALIASES.get(name, name)
        path = root / materialized
        raw = predecessor.read_regular(path, 8 << 20)
        info = path.lstat()
        require(stat.S_IMODE(info.st_mode) == (0o755 if expected["mode"] == "100755" else 0o644),
                "historical physical mode changed: " + name)
        require(identity(raw) == {k: expected[k] for k in ("bytes", "sha256", "git_blob")},
                "historical bytes changed: " + name)
        observed[name] = {"materialized": materialized, **expected}
        payloads[name] = raw
    return {"head": HISTORICAL_HEAD, "tree": HISTORICAL_TREE, "sources": observed,
            "full_checkout_claimed": False, "historical_execution_qualifies_current": False}, payloads

def authority(root):
    before, payloads = snapshot(root)
    with tempfile.TemporaryDirectory(prefix="trnm-v61-authority-") as temporary:
        view = Path(temporary).resolve(strict=True)
        for name, raw in payloads.items():
            path = view / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
            path.chmod(0o755 if SOURCES[name]["mode"] == "100755" else 0o644)
        document, graphs = predecessor.authority(view)
        for name, raw in payloads.items():
            require(predecessor.read_regular(view / name, 8 << 20) == raw,
                    "original authority changed its historical input")
    require(snapshot(root)[0] == before, "historical source interval changed")
    return document, graphs
