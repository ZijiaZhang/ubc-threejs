"""What was decided by eye on the sheets of step 6: the shapes (number of the example unit in kinds.npz) of every family of
small things. Everything that is not named here stays in the tiles."""

FAMILY = {
    'lamp': '''2159 5347 5309 2389 2362 5162 2415 5175 5167 1925 2352 2090 2319 2278 1675 2123 2267 2817 1342 1335 2677 5406 5493
        5492 5511 5496 5558 5467 5282 5426 5465 1719 2072 1908 2275 4848 2803 2084 1883 2077 2798 1876 1614 1321 5202 5176 5251 5123
        5334 5404 5407 5402 1289 2594 4760 4759 4757 4072 4071 2711 2766 4073 1645 2752 2727 1147 2703 4728 4730 1155 348 2643 2654
        3939 2724 4667 3005 3540 3539 157 190 4197 295 4839 4840''',
    'banner': '2445 2433 2431 2439 2441 2586 2650 2496',
    'phone': '2153 3249 3795 4808 4873 5298 5098 5171 5315 5188 4697 3783 5019 4075 4229',
    'sign': '''2774 4606 3762 4636 4026 2933 2735 4872 365 323 180 162 193 185 1648 1414 2624 1175 1084 1547 2540 2838 2840 3493 4860
        4616 2501 5124 2839 3272 3580 3082 3083 4085 2558 380 4863''',
    'directory': '''2786 3802 4605 4182 4615 4074 3280 2924 5109 4076 4805 3943 5401 3520 3749 2956 3752 5018 3750 4204 2503 2829 3333
        3541 3300 3940 3495 4198 4086 4644 4064 5288 3174 4931''',
    'bus': '311 5107 5272 5084 4626 2327 5085 5454 5437 5513',
    'flag': '3309 2629 2628 5466 5471 2630 220 212 225 209 233 213 232 223 216 3867',
    'sport': '3612 3611 3865 3866 4005 4227 4228 4003 4886 3716 2310 4087 4088 4089 4102 4813 4105 4104 4103',
    'play': '2318 3626 2768 3615 2588 4896 4900 4901 2567 3262 3260',
    'hoop': '''661 557 776 2633 2620 5140 5524 5318 1273 1511 1963 1775 1548 1360 1599 1662 1911 1918 2695 1216 1767 1404 1803 1633
        1457 1588 1487 1398 1799 1594 1585 1285 2715 2758 2813 3806 3805 3758 1640 1048 1795 1792 1788 1960 1072 1067 2144 5008 5012
        5015 5017 3766 2288 2374 2764 2709 5091 5178 5075 4625 4624''',
    'bollard': '''2000 2788 1422 2868 3879 3893 1745 862 980 1025 882 1012 1186 1203 2656 402 428 405 432 1865 1869 591 5093 1622 824
        2115 1572 1860 1236 1382 1505 1207 1295 1581 2725 1317 1619 1135 1137 1087 1041 1158 3808 3804 1163 1151 1246 1233 1079 1081
        138 130 274 354 2614 2639 2635 336 2604 3829 3317 2584 5061 105 118 2898 2911 2912 2899 1093 143 4773 4775 5291 3902''',
    'bench': '''2416 2339 1851 1818 1809 1846 2843 2741 2743 5082 5364 3817 5030 5029 2778 1896 1900 4192 1705 1711 1716 5090 5086 5081
        4203 3494 3946 821 3500 3507 4647 3291 3292 5083 2334 2335 2336 2337 2338 3820 4001 3769 3768 3767 2949 2953 2946 2800 4735
        4734 4733 4214 439 433 2120 2747 2737 3053 2776 2932 2929 3559 3560 3561 3562 2957 1131 3807 3803 2707 4674 282 340 286 242
        194 236 3328 3330 2648 5155 5201 5232 5145 5204 5153 5223 373 369 2592 2590 5504 5253 5505 5180 4033 4034 4035 4014 2602 163
        315 320 5486 1128 2646 5033 5034 5035 2517 5133 5137 5142 5127 5129 5130 3931 2572 2571 239 240 241 2563 2565 5365 5110 5481
        5297 5150 5310 359 360 361 362 5359 2569 2570 5411 5410 5413 135 3275''',
    'chair': '2259 3736 3738 3739 1103 2664 2665 249 1177 1167 328 151 289 280 3606 2483 3063',
    'table': '1886 1736 1738 3985 1142 198 204 186 181 376 2596 396 271 5328 5068 5250 3505 3506 3503 3504 2958 2959',
    'picnic': '1386 2684 2686 5122 5120 5114 5264 2717 4809 2722 5260 5349 5443 5440 3091 2954 3277 2728 3528 3529',
    'parasol': '2827 2489',
    'bin': '1263 1268 2078 2668 343 3173 2807 1880 5405 3748 3094 2928 5174 3184 3555 3773 4205 1893 2745 2682 4223 3332 4640 2705 399 5409',
    'hydrant': '2811 2770 1464 1253 2087 1997 1470 2699 2701 2830 5020 3763 4867 3821 4196 3609 2828 1258 4671 3542 4137',
    'bicycle': '3544 3549 3294 4629 4627 4628 4630 3178 3179 3181 3180 3177 3310 3311 3312 3691 3692 3693 4036 4037 4038 4040',
    'planter': '''4864 167 2963 2975 2977 5547 5549 5551 5553 5268 5269 5151 5172 5147 5292 5565 1249 2658 2660 5100 5101 5102 5103 5104
        5105 5169 5386 5390 5375 5387 5378 5382 5379 5374 5376 5383 5392 5385 5377 5380 5391 5394 2637 5348 5350 5351 3858 3861 5436
        5134''',
    'barrier': '5065 5337 5339 5266 5358 5064 5076 5445',
    'grate': '''4849 4206 2934 3242 3772 4066 5024 3755 3567 3564 3570 4077 3798 4874 4876 3824 3903 3205 4617 3513 4018 3785 4643 4029
        3185 3187 4907 3904''',
    'cover': '''4171 4161 3266 3894 3282 3283 3284 3287 3288 3289 3290 3514 4880 5003 5004 5005 5007 3786 3787 4816 4802 3577 3698 3701
        3689 3090 3182 3183 2836 2837 3326 3576 2944 3706 3707 4007 3572''',
    'pad': '''2942 2940 3479 5052 5059 5054 5055 3482 3553 3484 3552 3481 4774 4772 4619 4618 4677 4690 4684 4693 4679 4691 4688 4682
        4230 4240''',
}
FAMILY = {k: [int(q) for q in v.split()] for k, v in FAMILY.items()}
FLAT = {'grate', 'cover', 'pad'}                                  # lie on the slope of the ground: laid with a lean

# id | what it is | shapes, the example first | options
#   wide=.3     largest change of size along one axis (else .16)
#   lean        stands with the slope
#   flat=.02    lies on the slope; only what is that close to its top is compared, the rest is in the ground
#   turn=180    the example's front does not show to +z by itself: turn its frame by so much (counter-clockwise from above)
#   fit=.8      share of the surface within 1 cm that is enough (else .85), off=.03 distance of the worst twentieth (else .025)
KINDS = '''
lamp-globe | globe lamp on a dark post, 4.2 m | 2159 5347 | fit=.7 off=.035
lamp-disc | mall lamp with a flat ribbed disc, 4.5 m | 2389
lamp-walk | walk lamp with a flat cap, 4.5 m | 2362 5162 2415 5175 5167 | fit=.5 off=.045
lamp-acorn | acorn lantern on a dark post, 4.9 m | 1925
lamp-greenway | greenway lantern, 3.9 m | 2352
hawthorn-lantern | hawthorn lantern, 3.8 m | 5672
lamp-crossing | globe lamp with a wide foot, 4.4 m | 7314 7315 7317 7320
lamp-crossing-cap | walk lamp with a round cap, 4.3 m | 7311 7310
lamp-southern | street lamp with one arm, rings on the post, 5.6 m | 2090
lamp-globe-tall | globe lamp of the banner posts, 4.7 m | 2278
lamp-farm | globe lamp with collars, 4.2 m | 2319
lamp-road-short | road lamp with a short head, 5.7 m | 1675
lamp-road-pair | road lamp with a second lower head, 7.1 m | 1719
lamp-road-banner | road mast with walk lamp and banner, 11.3 m | 2123
lamp-road-12 | road lamp with a bent arm, 11.8 m | 1342 5465 5558 | off=.03
lamp-road-11 | road lamp with a longer bent arm, 11.4 m | 1335 5282
lamp-road-10 | road lamp with a bent arm, 10.6 m | 2677 5406 5426 5467
lamp-road-short-arm | road lamp with a bent arm, 9.8 m | 5493 5492
lamp-lane | lane lamp with two heads, banner and two flower baskets, 6.1 m | 2072
lamp-lane-low | the same with a lower second head, 5.9 m | 1908
lamp-dish | plain post with a flat dish, 3.9 m | 1321 5123
lamp-dish-tall | plain post with a flat dish, 5.5 m | 5202 5176
lamp-dish-block | post with a dish on a yellow block, 9 m | 5404 5407 | fit=.8 off=.09
floodlight-24 | floodlight mast, 24 m | 2267
floodlight-20 | floodlight mast, 20 m | 1289
floodlight-16 | floodlight mast with one head, 16.5 m | 2594 4760 4759 4757 | fit=.75 off=.05
floodlight-plaza | plaza mast with projectors, 15.8 m | 2817
lamp-fluted | fluted black post with a globe, 4.1 m | 2275
lamp-plaza | plaza lamp with a flat disc, 4.8 m | 1614
lamp-green-globe | green post with a globe, 3.9 m | 1876
lamp-grove | slim globe lamp, 4.4 m | 2084
lamp-grove-cap | lamp with a lit drum below a cap, 4.5 m | 1883
lamp-court | low globe lamp, 3.4 m | 2077
lamp-twin | road lamp with two opposite heads, 6.5 m | 2711
lamp-pale | pale post with a flat dish, 4.2 m | 1147
lamp-roundabout | lamp with side heads, 4.5 m | 1645
lamp-ball | black post with a large ball, 4 m | 2766
lamp-hooded | pale lamp with a hooded head, 3.3 m | 1155
lamp-drum | dark post with a green drum, 4.3 m | 2752
lamp-corner | dark post with a flat cap, 3.9 m | 2643
lamp-side | road lamp with a flat head, 5.9 m | 348
lamp-court-disc | disc lamp with a name plate, 4.3 m | 2798
lamp-hat | lantern below a hat, 4.8 m | 2703
lamp-market | road lamp with a short bow, 6.2 m | 2654
lamp-mall-banner | disc lamp with one long banner, 6.1 m | 2803
lamp-double-banner | lamp with two heads and a banner, 6.1 m | 4072 4071 | fit=.8 off=.04
lamp-boulevard | boulevard lamp with a banner, 6.5 m | 2724 4667 | fit=.7 off=2
mast-court | mast of the ball court, 15.9 m | 2727
lamp-box | box lamp on a post, 4.5 m | 157
lamp-angle | lamp with an angled head, 5.5 m | 190
lamp-column | opal garden column, 2.5 m | 295
light-string | string of bulbs between two posts | 4839 4840
pennant | cloth pennant on two arms | 2445
pennant-walk | cloth pennant in even stripes on two arms | pennant-walk | fit=.7 off=.2
pennant-southern | banner with lettering on two arms | 2433 2441 2431 2439 | fit=.6 off=.15
banner-driveway | cloth sign between two rods | 2496
phone-blue | blue help phone with a bent lamp arm, 3.6 m | 2153 5298 4808 4873 3249 3795 | fit=.75 off=.05 turn=180
phone-slim | blue help phone with a rod, 4.3 m | 5098 5188 5171 5315 | fit=.8 off=.06 turn=90
sign-parking | parking sign on a post | 1648
sign-walk | walking sign on a post | 1414
sign-stop | stop sign with a small plate | 365 | turn=180
sign-stop-plain | stop sign | 180 323 162 | fit=.8 off=.05 turn=180
sign-stop-plate | stop sign with a plate below | 193 185 | fit=.8 off=.04 turn=180
sign-back | square traffic sign | 1175 2624 2838 2840 | fit=.8 off=.04
sign-no-entry | no entry sign | 1547 | turn=180
sign-island | arrow sign of a traffic island | 1084 | turn=180
sign-exit-stop | stop sign with raised letters | 2735 | turn=180
sign-a-frame | folding sign with an arrow | 5677 5679 | fit=.7 off=.04
street-names | two street names on a post | 2774 4606 | fit=.5 off=2
street-names-plain | two street names on a post, plain | 4636 4026 | fit=.8 off=.04
plant-label | label at a plant | 2558 | turn=180
parking-meter | parking meter | 380 | turn=90
board | name board between two posts | 2503 3333 3541 2829 | wide=.25 fit=.8 off=.04 turn=180
map-directory | map directory | 2786
bus-stop | bus stop sign with timetable | 311 5107 5272 5084 | fit=.75 off=.045 turn=180
timetable-case | timetable case between two posts | 2327
corner-flag | corner flag of a playing field | 220 212 225 209 233 216 213 232 223 3867 | fit=.6 off=.2
flagpole-banner | short flagpole with an upright banner | 2630
flagpole | flagpole with a flag, 7.2 m | 2629 2628 | fit=.6 off=.2
goal-large | large goal with net | 3612 3611 4228 4003 4005 4227 3865 3866 3716 | lean fit=.05 off=.25 turn=180
goal-small | small goal with net | 4886 | lean
basketball | basketball standard | 2310 4087 4088
basketball-net | net of a basketball ring | 4089
court-net | sagging net of a ball court | 4105 4103 | lean fit=.7 off=.06
spring-rider | spring rider | 2318
stump-timber | timber stepping post | 2567 3262 3260
stump-round | round stepping post | 2588 4896 4900 4901 | wide=.3 fit=.6 off=.03
hoop | bicycle hoop | 661 776 2620 5140 1273
hoop-flat | bicycle hoop with a flat top | 557 5524
hoop-rail | bicycle hoop with a crossbar | 2633
hoop-dark | dark bicycle hoop with collars | 1511
hoop-galvanized | galvanized hoop with plates and bolts | 1963 1487
hoop-set-in | hoop set into the paving | 1360 1548 1767 1588 1799 1398
hoop-low | low hoop set into the paving | 1404 1285 2715
hoop-slim | slim hoop | 1216 1594
hoop-cuffs | hoop with bolted cuffs | 1775 1633
hoop-square-rail | square hoop with a crossbar | 2144 3766
hoop-slope | square hoop with a crossbar, stands with the slope | 5008 5012 5015 5017 | lean fit=.55 off=.06
stand-angled | angled cycle stand | 2288
loop-rack | loop rack with blue bands | 2374
hoop-square | dark square hoop | 1048
hoop-square-low | grey square hoop | 1072
hoop-footed | hoop on footings | 1599 2813 3805 3806 2758 | fit=.8 off=.045
hoop-plates | hoop on round plates | 3758
hoop-broad | broad hoop set into the paving | 2695
hoop-corners | hoop with a straight top and round corners | 1662
hoop-flange | hoop on dark flanges | 1911 1918
hoop-wide | wide hoop on footings | 1457
hoop-swing | hoop on pale footings | 1803 1585
hoop-double | pair of a round and a square hoop | 1640
hoop-roof | hoop with a sloping top | 1067
hoop-loops | dark square hoop with round corners | 1795 1792
hoop-connector | square hoop with round corners | 1788 1960 | fit=.8 off=.03
hoop-frame | pale square frame | 289
hoop-stand | round hoop of a garden | 6764
rack-bent | rack of bent tubes, tall | 2764
rack-tilted | rack of bent tubes, tilted | 2709
rack-hooks | rail rack with hooks | 5091
rack-hooks-short | short rail rack with hooks | 5178
rack-row | row of eleven hoops on a rail | 4625 4624
bollard | dark bollard with a light band | 862 980 1025 1186 1012 1203 882 2656 | wide=.2 off=.035
bollard-static | round bollard on a bronze base | 2000
bollard-chain | round bollard with chain eyes | 2788 2898 2911
bollard-collapsible | bollard that folds down | 2868
bollard-fixed | square bollard | 1422 2912 2899
bollard-lit | bollard with a lens, square | 3879 3893
bollard-bronze | bollard with a bronze foot | 1745
bollard-lobby | plain dark post | 824
bollard-walk | bollard with a walking figure | 1581 2725 | fit=.8 off=.03 turn=90
bollard-light | low bollard light | 591
bollard-slim | slim post with a collar | 402 428 405 432
bollard-slim-walk | slim post with a walking figure | 1135 1137 | turn=90
post-wood | square wooden post | 138 143
post-timber | thick low timber post | 130
bollard-yellow | bollard with a yellow band | 1622 | turn=-90
bollard-window | bollard light with a window | 1236
help-post | dark post with a yellow handle | 1093
bollard-cap | square post with a dark cap | 1572
bollard-ribbed | bollard with grooves | 1865 1869
bollard-sticker | bollard with a round sticker | 1382 | turn=90
bollard-grey-light | grey path light | 1041
bollard-rings | pale bollard with dark rings | 1505
bollard-navy | navy bollard on a footing | 1207
bollard-porch | porch light, 0.8 m | 1087
bollard-plaza | plain bollard with a light band | 274 354
bollard-steel | steel bollard with a domed cap | 2115
bollard-village | thick bollard with a walking figure | 1860 | turn=90
bollard-concrete | concrete bollard | 1295
bollard-pale | pale bollard | 1158
bollard-louvre | path light with louvres | 1317
bollard-service | dark bollard of the stores | 1163
bollard-market | pale bollard with a yellow band | 1151
bollard-entry | grey entry post | 336
post-slim | slim grey post | 7246 7245
post-grey | grey post, 1 m | 5721
bollard-anchor | pale bollard with a brown foot | 1619
bollard-gold | yellow bollard on a footing | 1246
bollard-point | bollard with a pointed cap | 1233
bollard-dome | thick bollard with a domed cap | 1079 1081
post-ring | square post with a ring | 2614
bollard-bright | yellow post | 2604 3829
bollard-path-light | tall path light | 3808 3804 | fit=.8 off=.04
post-square | dark square post with a pale cap | 105
post-chain | post of a chain with a cap | post
post-chain-round | round post of a chain | post-2025
chain | chain between two posts | chain-2025 | fit=.7 off=.04
bench | slatted bench with arms | 1851 1818 1846 2843 1809 2741 5082 garden-bench | wide=.3 fit=.8 off=.05
bench-long | long slatted bench with arms | 2743 | turn=180
bench-pale | pale slatted bench with metal arms | 1705 1711 5090 1716 5081 | wide=.3 fit=.8 off=.03
bench-mall | slatted seat on stone feet | 2416
bench-tube | bench with tube arms on two slabs | 2339 | turn=180
bench-metal | metal bench | 1896 1900 | turn=180
bench-memorial | bench with curved legs | 2778
bench-plank | plank on three feet | 439 433 | wide=.25 fit=.8 off=.04
bench-cedar | long cedar bench | 2946 2949 2953
bench-court | cedar bench with a low back | 821 | turn=180
stool | round concrete stool | 315 320 | wide=.35
seat-block | concrete seat block | 163 5137 5133
bench-slats | slatted bench without back on two feet | 1131 5204 5223 | wide=.3 fit=.8 off=.06
bench-stone | stone bench on two feet | 369 2590 | wide=.35 fit=.75 off=.035
bench-stone-short | short stone bench on two feet | 373 2592 5110 | wide=.35 fit=.75 off=.035
bench-seat | wooden seat on two feet | 282
bench-boulevard | plank bench on slabs | 194 236 | wide=.2 fit=.75 off=.03
bench-hoops | plank bench on two feet | 340
bench-cedar-stone | bench of cedar and stone | 4214
park-seat | park seat | 3817
bench-backrest | seat with a high back | 5030
table-tall | tall wooden table on slabs | 2800
bench-grove | long grove bench with an end block | 4735
bench-grove-plain | long grove bench | 4734
bench-terrace | terrace bench, 3.7 m | 2120
bench-walk | seat on three feet | 2747
bench-frame | bench frame on feet | 2737
bench-courtside | courtside bench | 4674
bench-pine | pine bench on two feet | 286
bench-orange | plank bench of a cycle stand | 242
bench-rose | garden bench with scrolled arms | 4192 | turn=180
table-silver | silvered table | 3768
bench-silver | silvered bench | 3767
bench-plinth | seat on a plinth | 2776
bench-curved | curved bench | 2707
lounger | wooden lounger | 5504 5505 | wide=.3 fit=.8 off=.03
bench-ledge | timber seat with a back on a ledge | 2334 2335 2336 2337 2338 | turn=180
bench-orchard | timber seat in the orchard | 4033 4034 4035
bench-barn | wooden bench on steel legs | 6464 6465 6467 | turn=180
bench-plaza | bench of the plaza | 239 240 241
platform | wooden platform | 359 360 361 362 | off=.035
seat-skate | concrete seat with skate stops | 5411 5410 5413
chair | cafe chair | 249 | turn=90
chair-folding | folding chair | 1103
chair-yellow | yellow folding chair | 2259 3736 3738 3739 | turn=180
chair-cafe | cafe chair with slats | 2664 2665
chair-terrace | terrace chair with slats | 1177 | turn=90
chair-cedar | cedar chair | 1167 | turn=90
chair-patio | blue patio chair | 328 | turn=180
chair-counter | yellow chair on two legs | 151 | turn=180
stool-folding | folding stool | 280
table-round | round cafe table | 198 204 5068 5328 | wide=.3 fit=.69 off=.045
table-folding | round folding table | 1736 1738 | fit=.8 off=.14
table-yellow | round yellow table | 1886
table-pedestal | square table on a pedestal | 3985
table-cafe | round table on a disc | 1142
table-terrace | round terrace table | 2596
table-cedar | round cedar table | 376
table-patio | square patio table | 186
table-frame | long patio table | 181
table-square | square folding table | 396
table-counter | round yellow table on a post | 271
picnic-pine | pine picnic table | 1386 2684 | wide=.3 fit=.75 off=.03
picnic-pine-long | long pine picnic table | 5120 2686 5122 | wide=.3 fit=.75 off=.03
picnic | grey picnic table on steel legs | 2717 2722 4809 5349 | wide=.3 fit=.75 off=.04
picnic-grove | grey picnic table | 3091 3277
picnic-cedar | cedar picnic table on steel legs | 2954
picnic-shared | long shared table | 3528 3529 | lean fit=.7 off=.03
picnic-play | grey picnic table of the playground | 3728
parasol | parasol | 2489
parasol-bare | parasol frame at a terrace table | 2827
cart-blue | blue rolling bin | 1263
cart-navy | navy rolling bin with a label | 2078
cart-service | blue service cart | 343
cart-street | blue rolling bin with a black lid | 2668
basket | slatted litter basket | 1893
sorting-station | sorting station with three openings | 1880
sorting-wide | wide sorting station | 2807
basket-round | round litter basket with a pale rim | 2745
basket-wood | round litter basket with wood slats | 2682
cart-wheeled | wheeled cart with a ribbed hood | 2705
post-box | red post box | 399
hydrant | red hydrant with a yellow cap | 1253
hydrant-short | red hydrant on a grey foot | 1464 1470 2699 2701 5020 | fit=.65 off=.04
hydrant-bolted | hydrant with bolts and yellow caps | 2811
hydrant-walk | hydrant with steel caps | 2770
hydrant-tall | tall hydrant on a grey foot | 2087
hydrant-orange | orange hydrant with steel caps | 1997
standpipe | red standpipe cap on concrete | 4137
bike-green | shared bicycle, green | 3544 3549 | wide=.02
bike-dark | dark bicycle | 3294 | wide=.02
bike-steel | city bicycle, steel blue or green | 4629 4628 | wide=.02 fit=.8 off=.04
bike-copper | city bicycle, copper or silver | 4627 4630 | wide=.02 fit=.8 off=.04
bike-share | red and white shared bicycle with basket and dock | 4036 4037 4038 4040 | wide=.02
bike-touring | touring bicycle with a bag | 3179 3181 | wide=.02
bike-blue | blue bicycle with a stand | 3178
bike-race | red racing bicycle | 3180
bike-teal | teal bicycle with a low frame | 3177
bike-carrier | bicycle with a carrier | 3311 3312 | wide=.02 fit=.8 off=.03
bike-white | white bicycle | 3310
bike-hub | plain bicycle, blue or black | 3691 3692 3693 | wide=.02 fit=.35 off=.1
planter-bowl | bowl with petunias | 4864
planter-trough | concrete trough | 167 5436
planter-bed | raised garden bed | 1249 2658 2660 | fit=.7 off=.06
planter-oval | dark oval planter | 5547 5549 5553 5551 | fit=.8 off=.04
planter-tub | concrete tub with plants | 5386 5375 5387 5380 5391 5390 5379 5374 5378 5392 5377 5382 5383 5376 5385 5394 | wide=.3 fit=.7 off=.05
planter-crate | square garden bed | 2637 5348 5350 5351 | fit=.7 off=.06
planter-pot | clay pot with flowers | 2963 2975 2977 | fit=.7 off=.12
planter-round | round concrete planter | 5268 5269 | fit=.8 off=.05
planter-urn | round urn with pebbles | 7304
planter-service | low box planter with a wooden lid | 5668
barrier | crowd barrier | 5065 5358 5064 | wide=.25 fit=.6 off=.08
barrier-short | short crowd barrier | 5337 5339
wheel-stop | wheel stop of a car park | 6770
wheel-stop-low | low wheel stop of a car park | 6767
wheel-stop-yellow | yellow wheel stop | 7272
block-verge | battered concrete block of a verge, 2.1 m and 1.6 m long | 7323 7922 7324 7325 7326 7327 | wide=.4 fit=.8 off=.03
block-precast | sloped precast stop | 5689
grate-tree | tree grate of the lane | 4849 | flat=.02
grate-tree-rust | rusted tree grate | 4066 | flat=.02
grate-inlet | drain inlet in a timber-coloured frame | 4206 | flat=.02
grate-iron | iron drain grate | 2934 | flat=.02
grate-iron-short | iron drain grate with 11 bars | 4018 4029 | flat=.02
grate-iron-tight | iron drain grate with 14 bars | 4643 | flat=.02
grate-steel | pale drain grate | 3205 | flat=.02
grate-steel-long | pale drain grate with 16 bars | 3903 | flat=.02
grate-rust | rusted drain grate | 3242 | flat=.02
grate-rust-wide | rusted drain grate with broad bars | 3785 | flat=.02
grate-rust-even | rusted drain grate with even bars | 4617 3513 | flat=.02
grate-dark | dark drain grate in a frame | 3755 3824 | flat=.02
grate-square | square grate in a concrete frame | 5024 | flat=.02
grate-fan | round grate in a slab | 4874 4876 | flat=.02
grate-curb | grate with a rusted hood | 3798 | flat=.02 turn=180
channel-drain | channel drain | 3567 3564 | flat=.02 wide=.35 fit=.75
floor-light | conical floor light | 4907 | flat=.2
paving-light | round light in the paving | 4171 4161 | flat=.02
cover-round | round barred cover | 3266 3514 4880 3786 3787 4802 4816 3698 3701 3689 2836 2837 | flat=.02 wide=.25
cover-weathered | weathered inspection cover | 3282 3289 3288 3290 3283 3284 3287 | flat=.02 wide=.45
cover-lid | patterned iron lid | 5005 5003 5004 5007 | flat=.02 wide=.45
cover-access | access cover with slots | 3894 | flat=.02
cover-drain | round drain cover with a rusted grate | 3182 3183 | flat=.02 wide=.25
'''


# why something stays, by its shape; what is not named here stands once
STAY = {
    'pad': 'field of warning domes: belongs to the paving, the fields differ in their rows',
    3904: 'flat reflector on the kerb', 118: 'fitting of a canopy', 3572: 'plank of a walk', 4007: 'plate of an entry', 135: 'part of a rail',
    2958: 'nursery bench full of plants, detailed already', 2959: 'nursery bench full of plants, detailed already', 5496: 'road lamp with a box on its post',
    5511: 'road lamp with a sensor on its arm', 4104: 'net that hangs down the slope', 5266: 'crowd barrier with more bars', 4196: 'hydrant on a taller foot',
    5607: 'arms of a banner without their cloth', 3275: 'paving of a garden corner', 4773: 'signs of the walk, the chain posts are taken out', 4775: 'signs of the walk, the chain posts are taken out',
}


def kinds(names=()):
    """[(id, what, shapes, options)]; names: numbers of the parts that cut.py has named"""
    out = []
    for line in KINDS.strip().splitlines():
        a = [q.strip() for q in line.split('|')]
        o = {}
        for w in (a[3].split() if len(a) > 3 else []):
            k, _, v = w.partition('=')
            o[k] = float(v) if v else True
        out.append((a[0], a[1], [int(q) if q.isdigit() else names[q] for q in a[2].split() if q.isdigit() or q in names], o))
    return out


# five shares of equal work for those who model: beginnings of the names, the longest one that fits counts
SHARES = {
    'A hoops, racks, bicycles': 'hoop loop stand-angled rack bike',
    'B lamps': 'lamp hawthorn floodlight mast light-string bollard-light bollard-window bollard-grey-light bollard-louvre bollard-porch bollard-path-light bollard-lit floor-light paving-light',
    'C bollards, signs, phones, stops, flags': 'bollard post chain help sign street plant-label parking board map bus timetable phone pennant banner corner-flag flagpole barrier wheel-stop block',
    'D benches, chairs, tables': 'bench park-seat seat stool stool-folding lounger platform table chair picnic parasol',
    'E bins, hydrants, planters, grates, sport and play': 'cart basket sorting post-box hydrant standpipe planter grate cover channel goal basketball court-net spring stump',
}


def share_of(name):
    q = [(len(w), s) for s, v in SHARES.items() for w in v.split() if name == w or name.startswith(w) and (w[-1] == '-' or not name[len(w)].isalnum())]
    return max(q)[1]
